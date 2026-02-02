'use client';

import { useState, useEffect, useCallback } from 'react';
import Link from 'next/link';
import { useQuery, useQueryClient } from '@tanstack/react-query';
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
} from 'lucide-react';
import { api } from '../../../lib/api';

export default function ProposalDetailPage() {
  const params = useParams();
  const proposalId = params.id as string;
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState('content');
  const [isGenerating, setIsGenerating] = useState(false);
  const [generationProgress, setGenerationProgress] = useState<any>(null);
  const [toast, setToast] = useState<{ type: 'success' | 'error'; message: string } | null>(null);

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

  // Poll for progress when generating
  useEffect(() => {
    if (!isGenerating) return;

    const poll = async () => {
      try {
        // Get progress from Redis via a simple check
        // For now, just refresh the proposal data periodically
        await refetch();

        // Check if content was generated
        if (proposal?.generated_sections && Object.keys(proposal.generated_sections).length > 0) {
          const currentSections = Object.keys(proposal.generated_sections).length;
          const targetSections = 2; // executive_summary + solution_overview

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

    const interval = setInterval(poll, 2000); // Poll every 2 seconds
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
      // Polling will track progress
    } catch (error) {
      setIsGenerating(false);
      setGenerationProgress(null);
      setToast({ type: 'error', message: 'Failed to start content generation' });
    }
  };

  const handleSubmit = async () => {
    try {
      await api.submitProposal(proposalId);
      refetch();
      setToast({ type: 'success', message: 'Proposal submitted for review!' });
    } catch (error) {
      setToast({ type: 'error', message: 'Failed to submit proposal' });
    }
  };

  const progressPercent = generationProgress
    ? Math.round(generationProgress.progress * 100)
    : 0;

  return (
    <div className="space-y-6">
      {/* Toast Notification */}
      {toast && (
        <div
          className={`fixed top-4 right-4 z-50 px-4 py-3 rounded-lg shadow-lg flex items-center gap-2 transition-all duration-300 ${toast.type === 'success'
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
          <button
            onClick={() => setToast(null)}
            className="ml-2 text-gray-400 hover:text-gray-600"
          >
            ×
          </button>
        </div>
      )}

      {/* Header */}

      <div>
        <Link
          href="/dashboard/proposals"
          className="inline-flex items-center text-sm text-gray-500 hover:text-gray-700"
        >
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
            <div
              className="bg-purple-600 h-2.5 rounded-full transition-all duration-500"
              style={{ width: `${progressPercent}%` }}
            ></div>
          </div>

          <p className="text-sm text-gray-600">
            {generationProgress?.message || 'Processing...'}
          </p>

          <div className="mt-3 flex items-center gap-2 text-sm text-gray-500">
            <span>Sections:</span>
            <span className="font-medium text-purple-700">
              {generationProgress?.sections_completed || 0} / {generationProgress?.sections_total || 2}
            </span>
          </div>
        </div>
      )}

      {/* Actions */}
      <div className="flex flex-wrap gap-3">
        {proposal.status === 'draft' && (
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
            { id: 'comments', label: 'Comments', icon: MessageSquare },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 py-4 px-1 border-b-2 font-medium text-sm ${activeTab === tab.id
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

      {/* Content */}
      {activeTab === 'content' && (
        <div className="space-y-4">
          {proposal.generated_sections && Object.keys(proposal.generated_sections).length > 0 ? (
            <div className="bg-white rounded-lg shadow">
              <div className="p-6">
                <h2 className="text-lg font-medium text-gray-900 mb-4">Generated Content</h2>
                <div className="space-y-4">
                  {Object.entries(proposal.generated_sections).map(([key, content]: [string, any]) => (
                    <div key={key} className="border border-gray-200 rounded-lg p-4">
                      <h3 className="font-medium text-gray-900 capitalize mb-2">
                        {key.replace(/_/g, ' ')}
                      </h3>
                      <div className="prose prose-sm max-w-none text-gray-700 whitespace-pre-wrap">
                        {content}
                      </div>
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
              {proposal.status === 'draft' && (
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

      {activeTab === 'comments' && (
        <div className="bg-white rounded-lg shadow p-6">
          <h2 className="text-lg font-medium text-gray-900 mb-4">Comments</h2>
          <p className="text-gray-500 text-center py-8">No comments yet</p>
        </div>
      )}

      {/* Metadata */}
      <div className="bg-gray-50 rounded-lg p-4 text-sm text-gray-600">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div><span className="font-medium">Author:</span> {proposal.author_name}</div>
          <div><span className="font-medium">Created:</span> {new Date(proposal.created_at).toLocaleDateString()}</div>
          <div><span className="font-medium">Version:</span> {proposal.version}</div>
          <div><span className="font-medium">Cost:</span> ${proposal.total_cost?.toFixed(2) || '0.00'}</div>
        </div>
      </div>
    </div>
  );
}
