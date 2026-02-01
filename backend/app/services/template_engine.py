"""Template engine with Jinja2 dynamic logic."""

import io
import re
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from docx import Document
from docx.shared import Inches, Pt
from jinja2 import Environment, BaseLoader, TemplateError, UndefinedError

from app.models.models import Template
from app.services.storage import get_storage_service


class TemplateVariableExtractor:
    """Extract variables from Jinja2 templates."""
    
    VARIABLE_REGEX = re.compile(r'\{\{\s*([\w\.]+)\s*\}\}')
    CONDITION_REGEX = re.compile(r'\{%\s*if\s+(.+?)\s*%\}')
    
    @classmethod
    def extract_variables(cls, text: str) -> List[str]:
        """Extract variable names from template text."""
        return list(set(cls.VARIABLE_REGEX.findall(text)))
    
    @classmethod
    def extract_conditions(cls, text: str) -> List[str]:
        """Extract condition expressions from template text."""
        return cls.CONDITION_REGEX.findall(text)


class TemplateEngine:
    """Engine for processing proposal templates with dynamic logic."""
    
    def __init__(self):
        self.jinja_env = Environment(
            loader=BaseLoader(),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self.storage = get_storage_service()
    
    async def render_template(
        self,
        template: Template,
        rfp_data: Dict[str, Any],
        proposal_data: Dict[str, Any],
        custom_variables: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Document, Dict[str, Any]]:
        """Render a template with dynamic logic.
        
        Args:
            template: Template model
            rfp_data: Processed RFP data
            proposal_data: Proposal-specific data
            custom_variables: Additional custom variables
            
        Returns:
            Tuple of (rendered Document, applied conditions log)
        """
        # Download template file
        bucket_name = template.storage_path.split("/")[0]
        object_name = template.storage_path.split("/")[1]
        template_bytes = await self.storage.download_file("templates", object_name)
        
        # Load DOCX
        doc = Document(io.BytesIO(template_bytes))
        
        # Prepare context
        context = self._build_context(rfp_data, proposal_data, custom_variables)
        
        # Apply dynamic sections based on conditions
        applied_conditions = self._apply_section_conditions(doc, template, context)
        
        # Render variables in remaining content
        self._render_document_variables(doc, context)
        
        return doc, applied_conditions
    
    def _build_context(
        self,
        rfp_data: Dict[str, Any],
        proposal_data: Dict[str, Any],
        custom_variables: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Build Jinja2 context from data."""
        context = {
            # RFP Information
            "rfp": {
                "title": rfp_data.get("title", ""),
                "customer_name": rfp_data.get("customer_name", ""),
                "domain": self._detect_domain(rfp_data),
                "requirements": rfp_data.get("requirements", []),
                "evaluation_criteria": rfp_data.get("evaluation_criteria", []),
                "constraints": rfp_data.get("constraints", []),
                "risks": rfp_data.get("risks", []),
            },
            # Proposal Information
            "proposal": {
                "title": proposal_data.get("title", ""),
                "author": proposal_data.get("author", {}),
                "created_date": proposal_data.get("created_date", ""),
            },
            # Helper functions
            "has_requirement": lambda category: any(
                r.get("category") == category for r in rfp_data.get("requirements", [])
            ),
            "has_technology": lambda tech: self._check_technology(rfp_data, tech),
            "count_requirements": lambda: len(rfp_data.get("requirements", [])),
        }
        
        # Add custom variables
        if custom_variables:
            context.update(custom_variables)
        
        return context
    
    def _detect_domain(self, rfp_data: Dict[str, Any]) -> str:
        """Detect RFP domain from content."""
        text = rfp_data.get("extracted_text", "").lower()
        
        domain_keywords = {
            "smart_city": ["smart city", "urban", "municipal", "city management"],
            "safe_city": ["safe city", "surveillance", "security", "cctv", "video analytics"],
            "data_center": ["data center", "datacenter", "cloud infrastructure", "server"],
            "iot": ["iot", "internet of things", "sensors", "connected devices"],
            "telecom": ["telecom", "5g", "network", "connectivity"],
            "healthcare": ["healthcare", "hospital", "medical", "health"],
            "finance": ["finance", "banking", "fintech", "payment"],
        }
        
        scores = {domain: sum(1 for kw in keywords if kw in text) 
                  for domain, keywords in domain_keywords.items()}
        
        if max(scores.values(), default=0) > 0:
            return max(scores, key=scores.get)
        return "general"
    
    def _check_technology(self, rfp_data: Dict[str, Any], tech: str) -> bool:
        """Check if RFP mentions specific technology."""
        text = rfp_data.get("extracted_text", "").lower()
        return tech.lower() in text
    
    def _apply_section_conditions(
        self,
        doc: Document,
        template: Template,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Apply conditional logic to template sections.
        
        This processes paragraphs that contain condition directives
        and removes or keeps them based on evaluation.
        """
        applied_conditions = {
            "included_sections": [],
            "excluded_sections": [],
            "evaluated_conditions": [],
        }
        
        structure = template.structure or {}
        condition_rules = structure.get("condition_rules", [])
        
        # Build set of sections to include/exclude
        sections_to_include = set()
        sections_to_exclude = set()
        
        for rule in condition_rules:
            condition = rule.get("condition", "")
            try:
                jinja_template = self.jinja_env.from_string(f"{{% if {condition} %}}true{{% endif %}}")
                result = jinja_template.render(context)
                
                evaluated = {
                    "condition": condition,
                    "result": result == "true",
                }
                applied_conditions["evaluated_conditions"].append(evaluated)
                
                if result == "true":
                    sections_to_include.update(rule.get("sections_to_include", []))
                    sections_to_exclude.update(rule.get("sections_to_exclude", []))
                    
            except (TemplateError, UndefinedError) as e:
                # Log error but don't fail
                applied_conditions["evaluated_conditions"].append({
                    "condition": condition,
                    "result": False,
                    "error": str(e),
                })
        
        # Process paragraphs
        paragraphs_to_remove = []
        for para in doc.paragraphs:
            # Check for section tags in paragraph
            section_id = self._extract_section_id(para.text)
            
            if section_id:
                if section_id in sections_to_exclude:
                    paragraphs_to_remove.append(para)
                    applied_conditions["excluded_sections"].append(section_id)
                elif sections_to_include and section_id not in sections_to_include:
                    paragraphs_to_remove.append(para)
                    applied_conditions["excluded_sections"].append(section_id)
                else:
                    applied_conditions["included_sections"].append(section_id)
        
        # Remove excluded paragraphs
        # Note: python-docx doesn't support direct removal, so we clear content
        for para in paragraphs_to_remove:
            para.clear()
        
        return applied_conditions
    
    def _extract_section_id(self, text: str) -> Optional[str]:
        """Extract section ID from paragraph text.
        
        Expected format: {{SECTION:section_id}} or similar marker
        """
        match = re.search(r'\{\{SECTION:(\w+)\}\}', text)
        return match.group(1) if match else None
    
    def _render_document_variables(self, doc: Document, context: Dict[str, Any]) -> None:
        """Render Jinja2 variables in document."""
        # Process paragraphs
        for para in doc.paragraphs:
            self._render_paragraph(para, context)
        
        # Process tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        self._render_paragraph(para, context)
    
    def _render_paragraph(self, para, context: Dict[str, Any]) -> None:
        """Render variables in a single paragraph."""
        full_text = para.text
        
        if not full_text or "{{" not in full_text:
            return
        
        try:
            template = self.jinja_env.from_string(full_text)
            rendered = template.render(context)
            
            # Replace text
            if rendered != full_text:
                para.clear()
                run = para.add_run(rendered)
                # Preserve formatting from first original run if exists
                if para.runs and len(para.runs) > 0:
                    original_run = para.runs[0]
                    run.bold = original_run.bold
                    run.italic = original_run.italic
                    run.font.size = original_run.font.size
                    
        except (TemplateError, UndefinedError):
            # Keep original if rendering fails
            pass
    
    def generate_proposal_structure(
        self,
        template: Template,
        rfp_data: Dict[str, Any],
    ) -> List[Dict[str, Any]]:
        """Generate the proposal structure based on template and RFP.
        
        Returns list of sections with their inclusion status.
        """
        structure = template.structure or {}
        sections = structure.get("sections", [])
        condition_rules = structure.get("condition_rules", [])
        
        context = self._build_context(rfp_data, {}, None)
        
        result = []
        for section in sections:
            section_id = section.get("id")
            condition = section.get("condition")
            
            included = True
            if condition:
                try:
                    jinja_template = self.jinja_env.from_string(
                        f"{{% if {condition} %}}true{{% endif %}}"
                    )
                    included = jinja_template.render(context) == "true"
                except (TemplateError, UndefinedError):
                    included = True  # Default to include on error
            
            result.append({
                **section,
                "included": included,
                "reason": "condition evaluated" if condition else "no condition",
            })
        
        return result
    
    def validate_template_structure(self, structure: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """Validate template structure.
        
        Returns (is_valid, list_of_errors)
        """
        errors = []
        
        sections = structure.get("sections", [])
        if not sections:
            errors.append("Template must have at least one section")
        
        # Check for duplicate section IDs
        section_ids = [s.get("id") for s in sections]
        duplicates = set([x for x in section_ids if section_ids.count(x) > 1])
        if duplicates:
            errors.append(f"Duplicate section IDs: {duplicates}")
        
        # Validate Jinja2 conditions
        for section in sections:
            condition = section.get("condition")
            if condition:
                try:
                    self.jinja_env.from_string(f"{{% if {condition} %}}test{{% endif %}}")
                except TemplateError as e:
                    errors.append(f"Invalid condition in section '{section.get('id')}': {e}")
        
        # Validate condition rules
        condition_rules = structure.get("condition_rules", [])
        for rule in condition_rules:
            condition = rule.get("condition", "")
            try:
                self.jinja_env.from_string(f"{{% if {condition} %}}test{{% endif %}}")
            except TemplateError as e:
                errors.append(f"Invalid rule condition: {e}")
        
        return len(errors) == 0, errors


# Singleton instance
_template_engine: Optional[TemplateEngine] = None


def get_template_engine() -> TemplateEngine:
    """Get template engine singleton."""
    global _template_engine
    if _template_engine is None:
        _template_engine = TemplateEngine()
    return _template_engine
