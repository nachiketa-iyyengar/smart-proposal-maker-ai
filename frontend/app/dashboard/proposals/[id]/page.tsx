'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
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
} from 'lucide-react';
import { api } from '../../../lib/api';

export default function ProposalDetailPage() {
  const params = useParams();
  const proposalId = params.id as string;
  const [activeTab, setActiveTab] = useState('content');

  const { data: proposal, isLoading, refetch } = useQuery({
    queryKey: ['proposal', proposalId],
    queryFn: () => api.getProposal(proposalId),
  });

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
    try {
      await api.generateProposalSections(proposalId, ['executive_summary', 'solution_overview']);
      alert('Generation started! Refresh to see results.');
    } catch (error) {
      alert('Failed to generate content');
    }
  };

  const handleSubmit = async () => {
    try {
      await api.submitProposal(proposalId);
      refetch();
      alert('Proposal submitted for review!');
    } catch (error) {
      alert('Failed to submit proposal');
    }
  };

  return (
    <div className="space-y-6">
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
            <span
              className={`px-3 py-1 text-sm font-medium rounded-full ${getStatusBadge(
                proposal.status
              )}`}
            >
              {proposal.status.replace('_', ' ')}
            </span>
          </div>
        </div>
      </div>

      {/* Actions */}
      <div className="flex flex-wrap gap-3">
        {proposal.status === 'draft' && (
          <>
            <button
              onClick={handleGenerate}
              className="inline-flex items-center gap-2 px-4 py-2 bg-purple-600 text-white rounded-md hover:bg-purple-700"
            >
              <Sparkles className="h-4 w-4" />
              Generate Content
            </button>
            <button
              onClick={handleSubmit}
              className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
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

      {/* Content */}
      {activeTab === 'content' && (
        <div className="space-y-4">
          {/* Generated Sections */}
          {proposal.generated_sections && Object.keys(proposal.generated_sections).length > 0 ? (
            <div className="bg-white rounded-lg shadow">
              <div className="p-6">
                <h2 className="text-lg font-medium text-gray-900 mb-4">Generated Content</h2>
                <div className="space-y-4">
                  {Object.entries(proposal.generated_sections).map(([key, content]: [string, any]) => (
                    <div key={key} className="border border-gray-200 rounded-lg p-4">
                      <h3 className="font-medium text-gray-900 capitalize mb-2">
                        {key.replace('_', ' ')}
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
                  className="inline-flex items-center gap-2 px-4 py-2 bg-purple-600 text-white rounded-md hover:bg-purple-700"
                >
                  <Sparkles className="h-4 w-4" />
                  Generate Content
                </button>
              )}
            </div>
          )}
        </div>
      )}

      {activeTab === 'comments' && (
        <div className="bg-white rounded-lg shadow p-6">
          <h2 className="text-lg font-medium text-gray-900 mb-4">Comments</h2>
          {proposal.comments?.length === 0 ? (
            <p className="text-gray-500 text-center py-8">No comments yet</p>
          ) : (
            <div className="space-y-4">
              {proposal.comments?.map((comment: any) => (
                <div key={comment.id} className="border-b border-gray-100 pb-4">
                  <div className="flex items-center gap-2 mb-2">
                    <span className="font-medium text-gray-900">{comment.user_name}</span>
                    <span className="text-sm text-gray-500">
                      {new Date(comment.created_at).toLocaleString()}
                    </span>
                  </div>
                  <p className="text-gray-700">{comment.content}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Metadata */}
      <div className="bg-gray-50 rounded-lg p-4 text-sm text-gray-600">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div>
            <span className="font-medium">Author:</span> {proposal.author_name}
          </div>
          <div>
            <span className="font-medium">Created:</span>{' '}
            {new Date(proposal.created_at).toLocaleDateString()}
          </div>
          <div>
            <span className="font-medium">Version:</span> {proposal.version}
          </div>
          <div>
            <span className="font-medium">Cost:</span> ${proposal.total_cost?.toFixed(2) || '0.00'}
          </div>
        </div>
      </div>
    </div>
  );
}
