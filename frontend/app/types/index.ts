// Types for Smart Proposal Maker

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: 'author' | 'collaborator' | 'supervisor' | 'admin';
  department?: string;
  is_active: boolean;
  created_at: string;
  last_login?: string;
}

export interface Template {
  id: string;
  name: string;
  description?: string;
  version: string;
  is_default: boolean;
  is_active: boolean;
  structure: TemplateStructure;
  created_at: string;
  updated_at: string;
}

export interface TemplateStructure {
  sections: TemplateSection[];
  variables: Record<string, any>;
  condition_rules: ConditionRule[];
}

export interface TemplateSection {
  id: string;
  title: string;
  description?: string;
  order: number;
  is_required: boolean;
  condition?: string;
  default_content?: string;
  content_guidelines?: string;
}

export interface ConditionRule {
  condition: string;
  sections_to_include: string[];
  sections_to_exclude?: string[];
}

export interface RFP {
  id: string;
  title: string;
  customer_name?: string;
  issue_date?: string;
  due_date?: string;
  processing_status: 'pending' | 'processing' | 'completed' | 'failed';
  processing_error?: string;
  requirements?: Requirement[];
  evaluation_criteria?: EvaluationCriterion[];
  constraints?: string[];
  risks?: RiskItem[];
  ambiguities?: string[];
  compliance_matrix?: Record<string, string[]>;
  processing_cost: number;
  created_at: string;
  processed_at?: string;
}

export interface Requirement {
  id: string;
  category: 'technical' | 'commercial' | 'legal';
  priority: 'mandatory' | 'desirable' | 'optional';
  text: string;
  section_reference?: string;
  page_number?: number;
}

export interface EvaluationCriterion {
  id: string;
  category: string;
  weight?: number;
  description: string;
}

export interface RiskItem {
  id: string;
  severity: 'high' | 'medium' | 'low';
  category: string;
  description: string;
  recommendation?: string;
}

export interface Proposal {
  id: string;
  title: string;
  status: 'draft' | 'in_review' | 'revision_needed' | 'pending_approval' | 'approved' | 'locked';
  template_id: string;
  template_name: string;
  rfp_id: string;
  rfp_title: string;
  author_id: string;
  author_name: string;
  supervisor_id?: string;
  supervisor_name?: string;
  locked_by?: string;
  locked_by_name?: string;
  locked_at?: string;
  content: Record<string, ProposalSectionContent>;
  generated_sections?: Record<string, string>;
  generation_cost: number;
  total_cost: number;
  created_at: string;
  updated_at: string;
  submitted_at?: string;
  approved_at?: string;
}

export interface ProposalSectionContent {
  section_id: string;
  title: string;
  content: string;
  is_generated: boolean;
  last_edited_by?: string;
  last_edited_at?: string;
  word_count?: number;
  status: 'draft' | 'reviewed' | 'approved';
}

export interface Comment {
  id: string;
  section_id: string;
  content: string;
  user_id: string;
  user_name: string;
  is_resolved: boolean;
  created_at: string;
}

export interface DashboardStats {
  total_proposals: number;
  proposals_by_status: Record<string, number>;
  recent_proposals: Proposal[];
  pending_reviews: number;
  total_cost_this_month: number;
  cost_alert_threshold: number;
  cost_alert_triggered: boolean;
}

export interface ExportRequest {
  proposal_id: string;
  format: 'docx' | 'pdf' | 'pptx';
  include_comments?: boolean;
}

export interface ApiError {
  detail: string | { message: string; errors?: string[] };
}
