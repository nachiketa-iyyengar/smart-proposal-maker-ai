"""RFP processing service with OCR and AI-based content extraction."""

import io
import logging
import re
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

import pypdf
from docx import Document

from app.core.config import get_settings
from app.models.models import RFP, ProcessingStatus
from app.services.cost_tracker import CostTracker
from app.services.llm_service import LLMService
from app.services.storage import get_storage_service

logger = logging.getLogger(__name__)
settings = get_settings()


class DocumentParser:
    """Parse documents and extract text."""
    
    @staticmethod
    def parse_pdf(file_bytes: bytes) -> str:
        """Extract text from PDF."""
        text = []
        try:
            pdf = pypdf.PdfReader(io.BytesIO(file_bytes))
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text.append(page_text)
        except Exception as e:
            logger.error(f"PDF parsing error: {e}")
            raise
        
        return "\n\n".join(text)
    
    @staticmethod
    def parse_docx(file_bytes: bytes) -> str:
        """Extract text from DOCX."""
        try:
            doc = Document(io.BytesIO(file_bytes))
            paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
            return "\n\n".join(paragraphs)
        except Exception as e:
            logger.error(f"DOCX parsing error: {e}")
            raise
    
    @staticmethod
    def parse_txt(file_bytes: bytes) -> str:
        """Extract text from plain text file."""
        try:
            return file_bytes.decode("utf-8")
        except UnicodeDecodeError:
            # Try other encodings
            for encoding in ["latin-1", "cp1252", "iso-8859-1"]:
                try:
                    return file_bytes.decode(encoding)
                except UnicodeDecodeError:
                    continue
            raise ValueError("Could not decode text file")


class RFPProcessor:
    """Process RFP documents: OCR, parse, and extract structured information."""
    
    def __init__(self):
        self.storage = get_storage_service()
        self.llm = LLMService()
        self.cost_tracker = CostTracker()
        self.parser = DocumentParser()
    
    async def process_rfp(self, rfp: RFP) -> RFP:
        """Process an RFP document end-to-end.
        
        Args:
            rfp: RFP model instance
            
        Returns:
            Updated RFP with extracted data
        """
        rfp.processing_status = ProcessingStatus.PROCESSING
        
        try:
            # Download file
            bucket_name = rfp.storage_path.split("/")[0]
            object_name = rfp.storage_path.split("/")[1]
            file_bytes = await self.storage.download_file("rfps", object_name)
            
            # Extract text based on file type
            extracted_text = await self._extract_text(
                file_bytes, 
                rfp.original_filename
            )
            rfp.extracted_text = extracted_text
            
            # AI-powered shredding
            shredding_result = await self._shred_rfp(extracted_text)
            
            # Update RFP with extracted data
            rfp.requirements = shredding_result.get("requirements", [])
            rfp.evaluation_criteria = shredding_result.get("evaluation_criteria", [])
            rfp.constraints = shredding_result.get("constraints", [])
            rfp.risks = shredding_result.get("risks", [])
            rfp.ambiguities = shredding_result.get("ambiguities", [])
            rfp.compliance_matrix = shredding_result.get("compliance_matrix", {})
            
            # Cost tracking
            rfp.processing_cost = shredding_result.get("cost", 0.0)
            rfp.token_usage = shredding_result.get("token_usage", {})
            
            rfp.processing_status = ProcessingStatus.COMPLETED
            rfp.processed_at = datetime.utcnow()
            
            logger.info(f"RFP {rfp.id} processed successfully")
            
        except Exception as e:
            rfp.processing_status = ProcessingStatus.FAILED
            rfp.processing_error = str(e)
            logger.error(f"RFP {rfp.id} processing failed: {e}")
            raise
        
        return rfp
    
    async def _extract_text(self, file_bytes: bytes, filename: str) -> str:
        """Extract text from document based on file type."""
        ext = filename.rsplit(".", 1)[-1].lower()
        
        if ext == "pdf":
            text = self.parser.parse_pdf(file_bytes)
            
            # Check if OCR is needed (little or no text extracted)
            if len(text.strip()) < 100:
                logger.info("PDF has limited text, attempting OCR...")
                text = await self._ocr_pdf(file_bytes)
            
            return text
            
        elif ext in ["docx", "doc"]:
            return self.parser.parse_docx(file_bytes)
            
        elif ext in ["txt", "md", "rtf"]:
            return self.parser.parse_txt(file_bytes)
            
        else:
            raise ValueError(f"Unsupported file type: {ext}")
    
    async def _ocr_pdf(self, file_bytes: bytes) -> str:
        """OCR a PDF document using OCRmyPDF."""
        try:
            import ocrmypdf
            from PIL import Image
            import pytesseract
        except ImportError:
            logger.warning("OCR libraries not available, returning empty text")
            return ""
        
        try:
            # Convert to PDF/A with OCR
            input_pdf = io.BytesIO(file_bytes)
            output_pdf = io.BytesIO()
            
            ocrmypdf.ocr(
                input_pdf,
                output_pdf,
                force_ocr=True,
                progress_bar=False,
            )
            
            # Extract text from OCR'd PDF
            output_pdf.seek(0)
            return self.parser.parse_pdf(output_pdf.read())
            
        except Exception as e:
            logger.error(f"OCR failed: {e}")
            return ""
    
    async def _shred_rfp(self, text: str) -> Dict[str, Any]:
        """Use LLM to extract structured information from RFP text.
        
        This is the core AI intelligence for understanding RFPs.
        """
        # Truncate text if too long
        max_chars = 15000  # ~token limit consideration
        truncated_text = text[:max_chars]
        if len(text) > max_chars:
            truncated_text += f"\n\n[... {len(text) - max_chars} characters truncated]"
        
        # Build extraction prompt
        prompt = self._build_extraction_prompt(truncated_text)
        
        # Call LLM (uses default provider from settings)
        response = await self.llm.complete(
            prompt=prompt,
            temperature=0.1,  # Low temperature for consistent extraction
            max_tokens=4000,
        )
        
        # Parse structured response
        result = self._parse_llm_response(response["content"])
        result["cost"] = response.get("cost", 0.0)
        result["token_usage"] = {
            "input_tokens": response.get("input_tokens", 0),
            "output_tokens": response.get("output_tokens", 0),
            "total_tokens": response.get("total_tokens", 0),
        }
        
        return result
    
    def _build_extraction_prompt(self, text: str) -> str:
        """Build the LLM prompt for RFP extraction."""
        return f"""You are an expert RFP analyst. Extract structured information from the following Request for Proposal (RFP) document.

Analyze the document and extract:
1. **Requirements**: Categorized as technical, commercial, or legal. Include priority (mandatory/desirable/optional).
2. **Evaluation Criteria**: How proposals will be scored/assessed.
3. **Constraints**: Budget, timeline, technical constraints.
4. **Risks**: Potential risks mentioned or implied.
5. **Ambiguities**: Unclear or contradictory requirements.
6. **Compliance Matrix**: Map requirements to standard proposal sections.

RFP Document:
---
{text}
---

Respond in this exact JSON structure:
```json
{{
  "requirements": [
    {{
      "id": "REQ-001",
      "category": "technical|commercial|legal",
      "priority": "mandatory|desirable|optional",
      "text": "requirement description",
      "section_reference": "Section X.Y",
      "page_number": 5
    }}
  ],
  "evaluation_criteria": [
    {{
      "id": "EC-001",
      "category": "technical|price|experience",
      "weight": 40,
      "description": "criterion description"
    }}
  ],
  "constraints": ["constraint 1", "constraint 2"],
  "risks": [
    {{
      "id": "RISK-001",
      "severity": "high|medium|low",
      "category": "technical|commercial|schedule",
      "description": "risk description",
      "recommendation": "mitigation suggestion"
    }}
  ],
  "ambiguities": ["ambiguity 1", "ambiguity 2"],
  "compliance_matrix": {{
    "executive_summary": ["REQ-001", "REQ-002"],
    "solution_overview": ["REQ-003"],
    "technical_approach": ["REQ-004", "REQ-005"]
  }}
}}
```

Guidelines:
- Assign unique IDs in format REQ-XXX, EC-XXX, RISK-XXX
- Be thorough but concise
- Capture implicit requirements, not just explicit ones
- Flag anything that seems unclear or contradictory
- Estimate page numbers if not explicitly stated
"""

    def _parse_llm_response(self, content: str) -> Dict[str, Any]:
        """Parse structured JSON from LLM response."""
        import json
        
        # Extract JSON from markdown code block
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', content, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            # Try to find raw JSON
            json_match = re.search(r'(\{.*\})', content, re.DOTALL)
            if json_match:
                json_str = json_match.group(1)
            else:
                json_str = content
        
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            # Return empty structure
            data = {
                "requirements": [],
                "evaluation_criteria": [],
                "constraints": [],
                "risks": [],
                "ambiguities": [],
                "compliance_matrix": {},
            }
        
        return data
    
    def get_compliance_summary(self, rfp: RFP) -> Dict[str, Any]:
        """Generate a compliance summary for an RFP."""
        requirements = rfp.requirements or []
        
        total_reqs = len(requirements)
        mandatory_reqs = sum(1 for r in requirements if r.get("priority") == "mandatory")
        desirable_reqs = sum(1 for r in requirements if r.get("priority") == "desirable")
        
        categories = {}
        for r in requirements:
            cat = r.get("category", "unknown")
            categories[cat] = categories.get(cat, 0) + 1
        
        return {
            "total_requirements": total_reqs,
            "mandatory": mandatory_reqs,
            "desirable": desirable_reqs,
            "by_category": categories,
            "risks_identified": len(rfp.risks or []),
            "ambiguities": len(rfp.ambiguities or []),
            "evaluation_criteria": len(rfp.evaluation_criteria or []),
        }


from datetime import datetime


# Singleton instance
_processor: Optional[RFPProcessor] = None


def get_rfp_processor() -> RFPProcessor:
    """Get RFP processor singleton."""
    global _processor
    if _processor is None:
        _processor = RFPProcessor()
    return _processor
