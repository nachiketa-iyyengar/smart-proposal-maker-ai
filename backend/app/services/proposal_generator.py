"""Proposal generation service."""

import io
import logging
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

from app.models.models import Proposal, ProposalStatus, RFP, Template
from app.services.cost_tracker import CostTracker
from app.services.llm_service import LLMService
from app.services.storage import get_storage_service
from app.services.template_engine import get_template_engine

logger = logging.getLogger(__name__)


class ProposalGenerator:
    """Generate proposal content using AI and templates."""
    
    # Section generation prompts
    SECTION_PROMPTS = {
        "executive_summary": """Write an Executive Summary for a proposal responding to the following RFP.

RFP Information:
- Title: {rfp_title}
- Customer: {customer_name}
- Key Requirements: {key_requirements}
- Evaluation Criteria: {evaluation_criteria}

Our Solution:
- Approach: {solution_approach}
- Key Differentiators: {differentiators}

Write a compelling executive summary (300-500 words) that:
1. Demonstrates understanding of customer challenges
2. Presents our solution clearly
3. Highlights key benefits and ROI
4. Establishes credibility
5. Includes a strong call to action

Tone: Professional, confident, customer-centric
""",
        "customer_challenges": """Analyze the RFP and identify customer challenges.

RFP Context:
{rfp_context}

List the top 3-5 customer challenges based on:
1. Explicitly stated pain points
2. Implicit needs from requirements
3. Industry context

For each challenge:
- Describe the challenge
- Explain its impact
- Link to specific RFP requirements

Format as structured text ready for proposal insertion.
""",
        "solution_overview": """Describe the solution overview for this proposal.

Customer Context:
- Industry: {domain}
- Requirements: {requirements}
- Constraints: {constraints}

Solution Elements:
{solution_elements}

Write a comprehensive solution overview (400-600 words) covering:
1. High-level solution architecture
2. Key components and capabilities
3. How it addresses customer challenges
4. Integration approach
5. Scalability and future-proofing
""",
        "technical_approach": """Detail the technical approach for implementing this solution.

Technical Requirements:
{technical_requirements}

Write about:
1. Technology stack and rationale
2. Architecture patterns
3. Implementation methodology
4. Quality assurance approach
5. Security and compliance measures

Be specific and technical while remaining accessible.
""",
        "implementation_plan": """Create an implementation and governance plan.

Project Context:
- Scope: {scope}
- Constraints: {constraints}
- Timeline: {timeline}

Include:
1. Project phases and milestones
2. Governance structure
3. Risk management approach
4. Communication plan
5. Success metrics

Format as professional project management content.
""",
        "risks_mitigations": """Analyze risks and propose mitigations.

RFP Risks Identified:
{rfp_risks}

Proposal Risks:
{proposal_risks}

Create a risk register with:
1. Risk description
2. Probability (High/Medium/Low)
3. Impact (High/Medium/Low)
4. Mitigation strategy
5. Contingency plan

Format as a professional table-ready structure.
""",
        "compliance_mapping": """Create a compliance mapping for the proposal.

Requirements:
{requirements}

For each requirement, indicate:
1. Compliance status (Fully Compliant / Partially Compliant / Alternative Proposed)
2. How we address it (section reference)
3. Evidence or proof point

Format as structured compliance matrix.
""",
    }
    
    def __init__(self):
        self.llm = LLMService()
        self.storage = get_storage_service()
        self.template_engine = get_template_engine()
        self.cost_tracker = CostTracker()
    
    async def generate_proposal(
        self,
        proposal: Proposal,
        sections_to_generate: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Generate proposal content using AI.
        
        Args:
            proposal: Proposal model
            sections_to_generate: Specific sections to generate (None = all)
            
        Returns:
            Dict with generated content and cost info
        """
        rfp = proposal.rfp
        template = proposal.template
        
        # Determine which sections to generate
        if sections_to_generate is None:
            sections_to_generate = list(self.SECTION_PROMPTS.keys())
        
        generated_content = {}
        total_cost = 0.0
        
        # Generate each section
        for section_id in sections_to_generate:
            if section_id not in self.SECTION_PROMPTS:
                continue
            
            try:
                content, cost = await self._generate_section(
                    section_id,
                    rfp,
                    proposal,
                )
                generated_content[section_id] = content
                total_cost += cost
                
            except Exception as e:
                logger.error(f"Failed to generate section {section_id}: {e}")
                generated_content[section_id] = f"[Error generating content: {str(e)}]"
        
        # Update proposal
        proposal.generated_sections = generated_content
        proposal.generation_cost = total_cost
        
        return {
            "generated_sections": generated_content,
            "total_cost": total_cost,
            "sections_generated": len(generated_content),
        }
    
    async def generate_section(
        self,
        section_id: str,
        proposal: Proposal,
    ) -> Dict[str, Any]:
        """Generate a single section and update proposal.
        
        Args:
            section_id: The section identifier to generate
            proposal: The proposal object
            
        Returns:
            Dict with content and cost info
        """
        rfp = proposal.rfp
        
        if section_id not in self.SECTION_PROMPTS:
            raise ValueError(f"Unknown section: {section_id}")
        
        content, cost = await self._generate_section(section_id, rfp, proposal)
        
        # Update proposal's generated_sections
        if proposal.generated_sections is None:
            proposal.generated_sections = {}
        proposal.generated_sections[section_id] = content
        
        # Update generation cost
        current_cost = proposal.generation_cost or 0.0
        proposal.generation_cost = current_cost + cost
        
        return {
            "content": content,
            "cost": cost,
            "section_id": section_id,
        }
    
    async def _generate_section(
        self,
        section_id: str,
        rfp: RFP,
        proposal: Proposal,
    ) -> Tuple[str, float]:
        """Generate a single section (internal method)."""
        
        # Build prompt context
        context = self._build_section_context(section_id, rfp, proposal)
        prompt_template = self.SECTION_PROMPTS[section_id]
        prompt = prompt_template.format(**context)
        
        # Call LLM (uses default provider from settings)
        response = await self.llm.complete(
            prompt=prompt,
            temperature=0.7,
            max_tokens=2000,
        )
        
        # Log cost
        await self.cost_tracker.log_cost(
            entity_type="proposal",
            entity_id=proposal.id,
            provider=response["provider"],
            model=response["model"],
            operation=f"generate_{section_id}",
            input_tokens=response["input_tokens"],
            output_tokens=response["output_tokens"],
            cost=response["total_cost"],
        )
        
        return response["content"], response["total_cost"]
    
    def _build_section_context(
        self,
        section_id: str,
        rfp: RFP,
        proposal: Proposal,
    ) -> Dict[str, str]:
        """Build context dictionary for section generation."""
        
        # Format requirements
        reqs = rfp.requirements or []
        key_reqs = "\n".join([
            f"- {r.get('text', '')} ({r.get('priority', 'unknown')})"
            for r in reqs[:10]  # Top 10
        ])
        
        # Format evaluation criteria
        criteria = rfp.evaluation_criteria or []
        eval_criteria = "\n".join([
            f"- {c.get('description', '')}"
            for c in criteria
        ])
        
        # Detect domain
        text = (rfp.extracted_text or "").lower()
        domain = "general"
        if "smart city" in text:
            domain = "Smart City"
        elif "data center" in text:
            domain = "Data Center"
        elif "security" in text or "surveillance" in text:
            domain = "Security"
        elif "iot" in text:
            domain = "IoT"
        
        context = {
            "rfp_title": rfp.title,
            "customer_name": rfp.customer_name or "the Customer",
            "key_requirements": key_reqs,
            "evaluation_criteria": eval_criteria,
            "constraints": "\n".join([f"- {c}" for c in (rfp.constraints or [])]),
            "domain": domain,
            "solution_approach": "Best-in-class solution addressing all requirements",
            "differentiators": "Technical excellence, proven methodology, strong track record",
            "rfp_context": rfp.extracted_text[:2000] if rfp.extracted_text else "",
            "solution_elements": "Comprehensive solution tailored to customer needs",
            "technical_requirements": "\n".join([
                f"- {r.get('text', '')}"
                for r in reqs if r.get('category') == 'technical'
            ]),
            "scope": "Full solution implementation as per RFP requirements",
            "timeline": "As specified in RFP",
            "rfp_risks": "\n".join([
                f"- {r.get('description', '')}"
                for r in (rfp.risks or [])
            ]),
            "proposal_risks": "Implementation risks, integration risks, timeline risks",
            "requirements": key_reqs,
        }
        
        return context
    
    async def build_final_document(
        self,
        proposal: Proposal,
    ) -> io.BytesIO:
        """Build the final proposal document.
        
        Args:
            proposal: Proposal with generated and edited content
            
        Returns:
            BytesIO containing the DOCX file
        """
        rfp_data = {
            "title": proposal.rfp.title,
            "customer_name": proposal.rfp.customer_name,
            "requirements": proposal.rfp.requirements,
            "evaluation_criteria": proposal.rfp.evaluation_criteria,
            "constraints": proposal.rfp.constraints,
            "extracted_text": proposal.rfp.extracted_text,
        }
        
        proposal_data = {
            "title": proposal.title,
            "content": proposal.content,
            "generated_sections": proposal.generated_sections,
            "author": {"name": proposal.author.full_name},
            "created_date": proposal.created_at.isoformat(),
        }
        
        # Render template with dynamic logic
        doc, applied_conditions = await self.template_engine.render_template(
            proposal.template,
            rfp_data,
            proposal_data,
        )
        
        logger.info(f"Built final document with conditions: {applied_conditions}")
        
        # Save to BytesIO
        output = io.BytesIO()
        doc.save(output)
        output.seek(0)
        
        return output
    
    async def export_to_format(
        self,
        proposal: Proposal,
        format: str,
    ) -> Tuple[io.BytesIO, str]:
        """Export proposal to specific format.
        
        Args:
            proposal: Proposal to export
            format: 'docx', 'pdf', or 'pptx'
            
        Returns:
            Tuple of (BytesIO, filename)
        """
        # Build DOCX first
        docx_bytes = await self.build_final_document(proposal)
        
        if format == "docx":
            filename = f"{proposal.title.replace(' ', '_')}_v{proposal.version}.docx"
            return docx_bytes, filename
        
        elif format == "pdf":
            # Convert DOCX to PDF
            pdf_bytes = await self._convert_to_pdf(docx_bytes)
            filename = f"{proposal.title.replace(' ', '_')}_v{proposal.version}.pdf"
            return pdf_bytes, filename
        
        elif format == "pptx":
            # Generate PPTX summary
            pptx_bytes = await self._generate_pptx(proposal)
            filename = f"{proposal.title.replace(' ', '_')}_v{proposal.version}.pptx"
            return pptx_bytes, filename
        
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    async def _convert_to_pdf(self, docx_bytes: io.BytesIO) -> io.BytesIO:
        """Convert DOCX to PDF."""
        try:
            # Use docx2pdf or similar
            # For now, return DOCX with note
            return docx_bytes
        except Exception as e:
            logger.error(f"PDF conversion failed: {e}")
            return docx_bytes
    
    async def _generate_pptx(self, proposal: Proposal) -> io.BytesIO:
        """Generate PPTX presentation from proposal."""
        from pptx import Presentation
        from pptx.util import Inches, Pt
        
        prs = Presentation()
        
        # Title slide
        title_slide = prs.slides.add_slide(prs.slide_layouts[0])
        title_slide.shapes.title.text = proposal.title
        subtitle = title_slide.placeholders[1]
        subtitle.text = f"Prepared for: {proposal.rfp.customer_name}"
        
        # Executive Summary slide
        summary_slide = prs.slides.add_slide(prs.slide_layouts[1])
        summary_slide.shapes.title.text = "Executive Summary"
        
        content = proposal.content.get("executive_summary", {}).get("content", "")
        if not content:
            content = proposal.generated_sections.get("executive_summary", "")
        
        body = summary_slide.placeholders[1]
        # Truncate for slide
        body.text = content[:500] + "..." if len(content) > 500 else content
        
        # Save
        output = io.BytesIO()
        prs.save(output)
        output.seek(0)
        
        return output


# Singleton instance
_generator: Optional[ProposalGenerator] = None


def get_proposal_generator() -> ProposalGenerator:
    """Get proposal generator singleton."""
    global _generator
    if _generator is None:
        _generator = ProposalGenerator()
    return _generator
