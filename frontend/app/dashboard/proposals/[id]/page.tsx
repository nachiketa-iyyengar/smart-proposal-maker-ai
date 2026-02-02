'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { useQuery, useQueryClient, useMutation } from '@tanstack/react-query';
import { useParams } from 'next/navigation';
import {
  ChevronLeft,
  FileText,
  Clock,
  CheckCircle,
  AlertCircle,
  Edit,
  Download,
  Send,
  Lock,
  MessageSquare,
  Sparkles,
  Loader2,
  RefreshCw,
  User,
  CornerDownRight,
  X,
  Save,
  Check,
  XCircle,
  ThumbsUp,
  ThumbsDown,
} from 'lucide-react';
import { api } from '../../../lib/api';

// Types
interface Comment {
  id: string;
  content: string;
  user_id: string;
  user_name: string;
  section_id: string;
  parent_id?: string;
  is_resolved: boolean;
  created_at: string;
}

export default function ProposalDetailPage() {
  const params = useParams();
  const proposalId = params.id as string;
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState('content');
  const [isGenerating, setIsGenerating] = useState(false);
  const [generationProgress, setGenerationProgress] = useState<any>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
  
  // Editing state
  const [editingSection, setEditingSection] = useState<string | null>(null);
  const [editContent, setEditContent] = useState('');
  
  // Comment state
  const [newComment, setNewComment] = useState('');
  const [commentSection, setCommentSection] = useState<string>('general');
  const [replyingTo, setReplyingTo] = useState<string | null>(null);
  const [replyContent, setReplyContent] = useState('');

  // Auto-dismiss toast after 5 seconds
  useEffect(() => {
    if (toast) {
      const timer = setTimeout(() => setToast(null), 5000);
      return () => clearTimeout(timer);
    }
  }, [toast]);

  const { data: proposal, isLoading, refetch } = useQuery({
    queryKey: ['proposal', proposalId],
    queryFn: () => api.getProposal(proposalId),
  });

  const { data: currentUser } = useQuery({
    queryKey: ['me'],
    queryFn: () => api.getMe(),
  });

  // Mutations
  const addCommentMutation = useMutation({
    mutationFn: ({ sectionId, content }: { sectionId: string; content: string }) =>
      api.addComment(proposalId, sectionId, content),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['proposal', proposalId] });
      setNewComment('');
      setReplyContent('');
      setReplyingTo(null);
      setToast({ type: 'success', message: 'Comment added successfully!' });
    },
    onError: () => {
      setToast({ type: 'error', message: 'Failed to add comment' });
    },
  });

  const updateProposalMutation = useMutation({
    mutationFn: ({ content }: { content: Record<string, any> }) =>
      api.updateProposal(proposalId, { content }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['proposal', proposalId] });
      setEditingSection(null);
      setToast({ type: 'success', message: 'Changes saved successfully!' });
    },
    onError: () => {
      setToast({ type: 'error', message: 'Failed to save changes' });
    },
  });

  // Poll for progress when generating
  useEffect(() => {
    if (!isGenerating) return;

    const poll = async () => {
      try {
        await refetch();

        if (proposal?.generated_sections && Object.keys(proposal.generated_sections).length > 0) {
          const currentSections = Object.keys(proposal.generated_sections).length;
          const targetSections = 2;

          setGenerationProgress({
            status: currentSections >= targetSections ? 'completed' : 'generating',
            progress: currentSections / targetSections,
            message: currentSections >= targetSections ? 'Complete!' : 'Generating...',
            sections_completed: currentSections,
            sections_total: targetSections,
          });

          if (currentSections >= targetSections) {
            setIsGenerating(false);
            setToast({ type: 'success', message: '✅ Content generated successfully!' });
          }
        }
      } catch (e) {
        console.error('Poll error:', e);
      }
    };

    const interval = setInterval(poll, 2000);
    return () => clearInterval(interval);
  }, [isGenerating, proposalId, refetch, proposal]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (!proposal) {
    return (
      <div className="text-center py-12">
        <AlertCircle className="h-12 w-12 text-red-400 mx-auto mb-4" />
        <h2 className="text-lg font-medium text-gray-900">Proposal not found</h2>
        <Link href="/dashboard/proposals" className="text-blue-600 hover:text-blue-700 mt-2 inline-block">
          Back to Proposals
        </Link>
      </div>
    );
  }

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'approved':
        return <CheckCircle className="h-6 w-6 text-green-500" />;
      case 'pending_approval':
        return <Clock className="h-6 w-6 text-blue-500" />;
      case 'locked':
        return <Lock className="h-6 w-6 text-purple-500" />;
      default:
        return <Edit className="h-6 w-6 text-gray-400" />;
    }
  };

  const getStatusBadge = (status: string) => {
    const styles: Record<string, string> = {
      draft: 'bg-gray-100 text-gray-800',
      in_review: 'bg-yellow-100 text-yellow-800',
      revision_needed: 'bg-orange-100 text-orange-800',
      pending_approval: 'bg-blue-100 text-blue-800',
      approved: 'bg-green-100 text-green-800',
      locked: 'bg-purple-100 text-purple-800',
    };
    return styles[status] || 'bg-gray-100 text-gray-800';
  };

  const handleGenerate = async () => {
    if (isGenerating) return;

    try {
      setIsGenerating(true);
      setGenerationProgress({
        status: 'starting',
        progress: 0,
        message: 'Initializing AI generation...',
        sections_completed: 0,
        sections_total: 2,
      });

      await api.generateProposalSections(proposalId, ['executive_summary', 'solution_overview']);
    } catch (error: any) {
      setIsGenerating(false);
      setGenerationProgress(null);
      const errorMessage = error.response?.data?.detail || 'Failed to start content generation';
      setToast({ type: 'error', message: errorMessage });
    }
  };

  const handleSubmit = async () => {
    try {
      await api.submitProposal(proposalId);
      refetch();
      setToast({ type: 'success', message: 'Proposal submitted for review!' });
    } catch (error: any) {
      const errorMessage = error.response?.data?.detail || 'Failed to submit proposal';
      setToast({ type: 'error', message: errorMessage });
    }
  };

  const handleReview = async (status: 'approved' | 'revision_needed') => {
    try {
      await api.reviewProposal(proposalId, status);
      refetch();
      const message = status === 'approved' ? 'Proposal approved!' : 'Revision requested';
      setToast({ type: 'success', message });
    } catch (error: any) {
      const errorMessage = error.response?.data?.detail || 'Failed to process review';
      setToast({ type: 'error', message: errorMessage });
    }
  };

  const startEditing = (sectionKey: string, content: string) => {
    setEditingSection(sectionKey);
    setEditContent(content);
  };

  const saveSection = (sectionKey: string) => {
    const currentContent = proposal.content || {};
    updateProposalMutation.mutate({
      content: {
        ...currentContent,
        [sectionKey]: {
          ...currentContent[sectionKey],
          content: editContent,
          last_edited_at: new Date().toISOString(),
        },
      },
    });
  };

  const cancelEditing = () => {
    setEditingSection(null);
    setEditContent('');
  };

  const submitComment = () => {
    if (!newComment.trim()) return;
    addCommentMutation.mutate({ sectionId: commentSection, content: newComment });
  };

  const submitReply = (parentId: string) => {
    if (!replyContent.trim()) return;
    addCommentMutation.mutate({ sectionId: `reply:${parentId}`, content: replyContent });
  };

  const progressPercent = generationProgress
    ? Math.round(generationProgress.progress * 100)
    : 0;

  // Get comments grouped by section
  const commentsBySection: Record<string, Comment[]> = {};
  proposal.comments?.forEach((comment: Comment) => {
    const section = comment.section_id || 'general';
    if (!commentsBySection[section]) {
      commentsBySection[section] = [];
    }
    commentsBySection[section].push(comment);
  });

  // Check if user is supervisor
  const isSupervisor = currentUser && (
    proposal.supervisor_id === currentUser.id || currentUser.role === 'supervisor' || currentUser.role === 'admin'
  );
  const canEdit = (proposal.status === 'draft' || proposal.status === 'revision_needed') && 
    proposal.author_id === currentUser?.id;

  return (
    <div className="space-y-6">
      {/* Toast Notification */}
      {toast && (
        <div
          className={`fixed top-4 right-4 z-50 px-4 py-3 rounded-lg shadow-lg flex items-center gap-2 transition-all duration-300 ${
            toast.type === 'success'
              ? 'bg-green-50 border border-green-200 text-green-800'
              : 'bg-red-50 border border-red-200 text-red-800'
          }`}
        >
          {toast.type === 'success' ? (
            <CheckCircle className="h-5 w-5 text-green-500" />
          ) : (
            <AlertCircle className="h-5 w-5 text-red-500" />
          )}
          <span>{toast.message}</span>
          <button onClick={() => setToast(null)} className="ml-2 text-gray-400 hover:text-gray-600">×</button>
        </div>
      )}

      {/* Header */}
      <div>
        <Link href="/dashboard/proposals" className="inline-flex items-center text-sm text-gray-500 hover:text-gray-700">
          <ChevronLeft className="h-4 w-4 mr-1" />
          Back to Proposals
        </Link>
        <div className="mt-4 flex items-start justify-between">
          <div className="flex items-center gap-3">
            {getStatusIcon(proposal.status)}
            <div>
              <h1 className="text-2xl font-bold text-gray-900">{proposal.title}</h1>
              <p className="text-gray-500">
                RFP: {proposal.rfp_title} • Template: {proposal.template_name}
              </p>
              <p className="text-sm text-gray-400 mt-1">
                Supervisor: {proposal.supervisor_name || 'Not assigned'}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span className={`px-3 py-1 text-sm font-medium rounded-full ${getStatusBadge(proposal.status)}`}>
              {proposal.status.replace('_', ' ')}
            </span>
          </div>
        </div>
      </div>

      {/* Generation Progress Panel */}
      {isGenerating && (
        <div className="bg-gradient-to-r from-purple-50 to-blue-50 rounded-lg border border-purple-200 p-6">
          <div className="flex items-center gap-3 mb-4">
            <Loader2 className="h-5 w-5 text-purple-600 animate-spin" />
            <h3 className="font-medium text-gray-900">Generating Content...</h3>
            <span className="text-sm text-gray-500">{progressPercent}%</span>
          </div>
          <div className="w-full bg-gray-200 rounded-full h-2.5 mb-3">
            <div className="bg-purple-600 h-2.5 rounded-full transition-all duration-500" style={{ width: `${progressPercent}%` }}></div>
          </div>
          <p className="text-sm text-gray-600">{generationProgress?.message || 'Processing...'}</p>
        </div>
      )}

      {/* Actions */}
      <div className="flex flex-wrap gap-3">
        {/* Author Actions */}
        {(proposal.status === 'draft' || proposal.status === 'revision_needed') && (
          <>
            <button
              onClick={handleGenerate}
              disabled={isGenerating}
              className="inline-flex items-center gap-2 px-4 py-2 bg-purple-600 text-white rounded-md hover:bg-purple-700 disabled:opacity-50"
            >
              {isGenerating ? (
                <><Loader2 className="h-4 w-4 animate-spin" /> Generating...</>
              ) : (
                <><Sparkles className="h-4 w-4" /> Generate Content</>
              )}
            </button>
            <button
              onClick={handleSubmit}
              disabled={isGenerating}
              className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
              Submit for Review
            </button>
          </>
        )}

        {/* Supervisor Review Actions */}
        {proposal.status === 'pending_approval' && isSupervisor && (
          <>
            <button
              onClick={() => handleReview('approved')}
              className="inline-flex items-center gap-2 px-4 py-2 bg-green-600 text-white rounded-md hover:bg-green-700"
            >
              <ThumbsUp className="h-4 w-4" />
              Approve
            </button>
            <button
              onClick={() => handleReview('revision_needed')}
              className="inline-flex items-center gap-2 px-4 py-2 bg-orange-600 text-white rounded-md hover:bg-orange-700"
            >
              <ThumbsDown className="h-4 w-4" />
              Request Revision
            </button>
          </>
        )}

        <button className="inline-flex items-center gap-2 px-4 py-2 border border-gray-300 text-gray-700 rounded-md hover:bg-gray-50">
          <Download className="h-4 w-4" />
          Export
        </button>
        <button onClick={() => refetch()} className="inline-flex items-center gap-2 px-4 py-2 border border-gray-300 text-gray-700 rounded-md hover:bg-gray-50">
          <RefreshCw className="h-4 w-4" />
          Refresh
        </button>
      </div>

      {/* Tabs */}
      <div className="border-b border-gray-200">
        <nav className="-mb-px flex space-x-8">
          {[
            { id: 'content', label: 'Content', icon: FileText },
            { id: 'comments', label: `Comments (${proposal.comments?.length || 0})`, icon: MessageSquare },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 py-4 px-1 border-b-2 font-medium text-sm ${
                activeTab === tab.id
                  ? 'border-blue-500 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              }`}
            >
              <tab.icon className="h-4 w-4" />
              {tab.label}
            </button>
          ))}
        </nav>
      </div>

      {/* Content Tab */}
      {activeTab === 'content' && (
        <div className="space-y-4">
          {proposal.generated_sections && Object.keys(proposal.generated_sections).length > 0 ? (
            <div className="bg-white rounded-lg shadow">
              <div className="p-6">
                <h2 className="text-lg font-medium text-gray-900 mb-4">Generated Content</h2>
                <div className="space-y-4">
                  {Object.entries(proposal.generated_sections).map(([key, content]: [string, any]) => (
                    <div key={key} className="border border-gray-200 rounded-lg p-4">
                      <div className="flex items-center justify-between mb-3">
                        <h3 className="font-medium text-gray-900 capitalize">
                          {key.replace(/_/g, ' ')}
                        </h3>
                        <div className="flex items-center gap-2">
                          {/* Comment count badge */}
                          {commentsBySection[key] && commentsBySection[key].length > 0 && (
                            <span className="text-xs bg-yellow-100 text-yellow-800 px-2 py-0.5 rounded-full">
                              {commentsBySection[key].length} comment{commentsBySection[key].length > 1 ? 's' : ''}
                            </span>
                          )}
                          {canEdit && (
                            <button
                              onClick={() => startEditing(key, content)}
                              className="text-sm text-blue-600 hover:text-blue-700 flex items-center gap-1"
                            >
                              <Edit className="h-3.5 w-3.5" />
                              Edit
                            </button>
                          )}
                        </div>
                      </div>

                      {editingSection === key ? (
                        <div className="space-y-3">
                          <textarea
                            value={editContent}
                            onChange={(e) => setEditContent(e.target.value)}
                            className="w-full h-48 p-3 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500 text-sm"
                            placeholder="Edit this section..."
                          />
                          <div className="flex justify-end gap-2">
                            <button
                              onClick={cancelEditing}
                              className="px-3 py-1.5 text-sm text-gray-600 hover:text-gray-800 flex items-center gap-1"
                            >
                              <X className="h-4 w-4" />
                              Cancel
                            </button>
                            <button
                              onClick={() => saveSection(key)}
                              disabled={updateProposalMutation.isPending}
                              className="px-3 py-1.5 text-sm bg-blue-600 text-white rounded hover:bg-blue-700 flex items-center gap-1 disabled:opacity-50"
                            >
                              <Save className="h-4 w-4" />
                              {updateProposalMutation.isPending ? 'Saving...' : 'Save'}
                            </button>
                          </div>
                        </div>
                      ) : (
                        <div 
                          className="prose prose-sm max-w-none text-gray-700 whitespace-pre-wrap cursor-pointer"
                          onClick={() => canEdit && startEditing(key, content)}
                        >
                          {proposal.content?.[key]?.content || content}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="bg-white rounded-lg shadow p-12 text-center">
              <Sparkles className="h-12 w-12 text-gray-300 mx-auto mb-4" />
              <h3 className="text-lg font-medium text-gray-900 mb-2">No content generated yet</h3>
              <p className="text-gray-500 mb-4">
                Use AI to generate proposal content based on the RFP analysis
              </p>
              {canEdit && (
                <button
                  onClick={handleGenerate}
                  disabled={isGenerating}
                  className="inline-flex items-center gap-2 px-4 py-2 bg-purple-600 text-white rounded-md hover:bg-purple-700 disabled:opacity-50"
                >
                  {isGenerating ? (
                    <><Loader2 className="h-4 w-4 animate-spin" /> Generating...</>
                  ) : (
                    <><Sparkles className="h-4 w-4" /> Generate Content</>
                  )}
                </button>
              )}
            </div>
          )}
        </div>
      )}

      {/* Comments Tab */}
      {activeTab === 'comments' && (
        <div className="space-y-6">
          {/* Add Comment Form */}
          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-lg font-medium text-gray-900 mb-4">Add a Comment</h3>
            <div className="space-y-3">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Section (optional)</label>
                <select
                  value={commentSection}
                  onChange={(e) => setCommentSection(e.target.value)}
                  className="w-full md:w-64 border border-gray-300 rounded-md px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500"
                >
                  <option value="general">General Comment</option>
                  {proposal.generated_sections && Object.keys(proposal.generated_sections).map((key) => (
                    <option key={key} value={key}>
                      {key.replace(/_/g, ' ').replace(/\b\w/g, (l: string) => l.toUpperCase())}
                    </option>
                  ))}
                </select>
              </div>
              <textarea
                value={newComment}
                onChange={(e) => setNewComment(e.target.value)}
                placeholder="Write your comment or feedback..."
                className="w-full h-24 p-3 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500 text-sm"
              />
              <div className="flex justify-end">
                <button
                  onClick={submitComment}
                  disabled={!newComment.trim() || addCommentMutation.isPending}
                  className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 text-sm"
                >
                  {addCommentMutation.isPending ? 'Posting...' : 'Post Comment'}
                </button>
              </div>
            </div>
          </div>

          {/* Comments List */}
          <div className="bg-white rounded-lg shadow">
            <div className="p-6">
              <h3 className="text-lg font-medium text-gray-900 mb-4">
                Comments ({proposal.comments?.length || 0})
              </h3>
              
              {!proposal.comments || proposal.comments.length === 0 ? (
                <div className="text-center py-8">
                  <MessageSquare className="h-12 w-12 text-gray-300 mx-auto mb-3" />
                  <p className="text-gray-500">No comments yet</p>
                  <p className="text-sm text-gray-400 mt-1">
                    Be the first to share feedback on this proposal
                  </p>
                </div>
              ) : (
                <div className="space-y-4">
                  {proposal.comments
                    ?.filter((c: Comment) => !c.parent_id) // Top-level comments only
                    .map((comment: Comment) => (
                    <div key={comment.id} className="border-b border-gray-100 last:border-0 pb-4 last:pb-0">
                      <div className="flex items-start gap-3">
                        <div className="w-8 h-8 rounded-full bg-blue-100 flex items-center justify-center text-sm font-medium text-blue-700 flex-shrink-0">
                          {comment.user_name?.charAt(0).toUpperCase() || 'U'}
                        </div>
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="font-medium text-gray-900">{comment.user_name}</span>
                            <span className="text-xs text-gray-500">
                              {new Date(comment.created_at).toLocaleString()}
                            </span>
                            {comment.section_id && comment.section_id !== 'general' && (
                              <span className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded">
                                {comment.section_id.replace(/_/g, ' ')}
                              </span>
                            )}
                          </div>
                          <p className="text-gray-700 mt-1 text-sm">{comment.content}</p>
                          
                          {/* Reply button */}
                          <button
                            onClick={() => setReplyingTo(replyingTo === comment.id ? null : comment.id)}
                            className="text-sm text-blue-600 hover:text-blue-700 mt-2"
                          >
                            Reply
                          </button>

                          {/* Reply form */}
                          {replyingTo === comment.id && (
                            <div className="mt-3 space-y-2">
                              <textarea
                                value={replyContent}
                                onChange={(e) => setReplyContent(e.target.value)}
                                placeholder="Write a reply..."
                                className="w-full h-20 p-2 border border-gray-300 rounded-md text-sm"
                              />
                              <div className="flex gap-2">
                                <button
                                  onClick={() => submitReply(comment.id)}
                                  disabled={!replyContent.trim()}
                                  className="px-3 py-1 bg-blue-600 text-white rounded text-sm hover:bg-blue-700 disabled:opacity-50"
                                >
                                  Reply
                                </button>
                                <button
                                  onClick={() => setReplyingTo(null)}
                                  className="px-3 py-1 text-gray-600 hover:text-gray-800 text-sm"
                                >
                                  Cancel
                                </button>
                              </div>
                            </div>
                          )}

                          {/* Replies */}
                          {proposal.comments
                            ?.filter((c: Comment) => c.parent_id === comment.id)
                            .map((reply: Comment) => (
                            <div key={reply.id} className="mt-3 ml-6 flex items-start gap-2">
                              <CornerDownRight className="h-4 w-4 text-gray-400 mt-1" />
                              <div className="flex-1 bg-gray-50 rounded-lg p-3">
                                <div className="flex items-center gap-2">
                                  <span className="font-medium text-gray-900 text-sm">{reply.user_name}</span>
                                  <span className="text-xs text-gray-500">
                                    {new Date(reply.created_at).toLocaleString()}
                                  </span>
                                </div>
                                <p className="text-gray-700 mt-1 text-sm">{reply.content}</p>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Metadata */}
      <div className="bg-gray-50 rounded-lg p-4 text-sm text-gray-600">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div><span className="font-medium">Author:</span> {proposal.author_name}</div>
          <div><span className="font-medium">Supervisor:</span> {proposal.supervisor_name || 'Not assigned'}</div>
          <div><span className="font-medium">Created:</span> {new Date(proposal.created_at).toLocaleDateString()}</div>
          <div><span className="font-medium">Version:</span> {proposal.version}</div>
          <div><span className="font-medium">Cost:</span> ${proposal.total_cost?.toFixed(2) || '0.00'}</div>
        </div>
      </div>
    </div>
  );
}
