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
  RefreshCw,
  Download,
  List,
  AlertTriangle,
  Target,
} from 'lucide-react';
import { api } from '../../../lib/api';

export default function RFPDetailPage() {
  const params = useParams();
  const rfpId = params.id as string;
  const [activeTab, setActiveTab] = useState('overview');

  const { data: rfp, isLoading, refetch } = useQuery({
    queryKey: ['rfp', rfpId],
    queryFn: () => api.getRFP(rfpId),
  });

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (!rfp) {
    return (
      <div className="text-center py-12">
        <AlertCircle className="h-12 w-12 text-red-400 mx-auto mb-4" />
        <h2 className="text-lg font-medium text-gray-900">RFP not found</h2>
        <Link href="/dashboard/rfps" className="text-blue-600 hover:text-blue-700 mt-2 inline-block">
          Back to RFPs
        </Link>
      </div>
    );
  }

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle className="h-6 w-6 text-green-500" />;
      case 'processing':
        return <Clock className="h-6 w-6 text-yellow-500 animate-pulse" />;
      case 'failed':
        return <AlertCircle className="h-6 w-6 text-red-500" />;
      default:
        return <Clock className="h-6 w-6 text-gray-400" />;
    }
  };

  const getStatusBadge = (status: string) => {
    const styles: Record<string, string> = {
      pending: 'bg-gray-100 text-gray-800',
      processing: 'bg-yellow-100 text-yellow-800',
      completed: 'bg-green-100 text-green-800',
      failed: 'bg-red-100 text-red-800',
    };
    return styles[status] || 'bg-gray-100 text-gray-800';
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <Link
          href="/dashboard/rfps"
          className="inline-flex items-center text-sm text-gray-500 hover:text-gray-700"
        >
          <ChevronLeft className="h-4 w-4 mr-1" />
          Back to RFPs
        </Link>
        <div className="mt-4 flex items-start justify-between">
          <div className="flex items-center gap-3">
            {getStatusIcon(rfp.processing_status)}
            <div>
              <h1 className="text-2xl font-bold text-gray-900">{rfp.title}</h1>
              <p className="text-gray-500">
                {rfp.customer_name && `Customer: ${rfp.customer_name} • `}
                Uploaded: {new Date(rfp.created_at).toLocaleDateString()}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span
              className={`px-3 py-1 text-sm font-medium rounded-full ${getStatusBadge(
                rfp.processing_status
              )}`}
            >
              {rfp.processing_status}
            </span>
            {rfp.processing_status === 'failed' && (
              <button
                onClick={() => api.reprocessRFP(rfpId).then(() => refetch())}
                className="p-2 text-blue-600 hover:bg-blue-50 rounded-md"
                title="Reprocess"
              >
                <RefreshCw className="h-5 w-5" />
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="border-b border-gray-200">
        <nav className="-mb-px flex space-x-8">
          {[
            { id: 'overview', label: 'Overview', icon: FileText },
            { id: 'requirements', label: 'Requirements', icon: List },
            { id: 'risks', label: 'Risks & Issues', icon: AlertTriangle },
            { id: 'compliance', label: 'Compliance', icon: Target },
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
      <div className="bg-white rounded-lg shadow">
        {activeTab === 'overview' && (
          <div className="p-6">
            <h2 className="text-lg font-medium text-gray-900 mb-4">Document Overview</h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
              <div className="bg-blue-50 rounded-lg p-4">
                <p className="text-sm text-blue-600 font-medium">Requirements</p>
                <p className="text-2xl font-bold text-blue-900">
                  {rfp.requirements?.length || 0}
                </p>
              </div>
              <div className="bg-yellow-50 rounded-lg p-4">
                <p className="text-sm text-yellow-600 font-medium">Evaluation Criteria</p>
                <p className="text-2xl font-bold text-yellow-900">
                  {rfp.evaluation_criteria?.length || 0}
                </p>
              </div>
              <div className="bg-red-50 rounded-lg p-4">
                <p className="text-sm text-red-600 font-medium">Risks Identified</p>
                <p className="text-2xl font-bold text-red-900">
                  {rfp.risks?.length || 0}
                </p>
              </div>
            </div>

            <div className="border-t border-gray-200 pt-4">
              <h3 className="font-medium text-gray-900 mb-2">File Information</h3>
              <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <dt className="text-sm font-medium text-gray-500">Original Filename</dt>
                  <dd className="mt-1 text-sm text-gray-900">{rfp.original_filename}</dd>
                </div>
                <div>
                  <dt className="text-sm font-medium text-gray-500">File Size</dt>
                  <dd className="mt-1 text-sm text-gray-900">
                    {(rfp.file_size / 1024 / 1024).toFixed(2)} MB
                  </dd>
                </div>
                <div>
                  <dt className="text-sm font-medium text-gray-500">Processing Cost</dt>
                  <dd className="mt-1 text-sm text-gray-900">${rfp.processing_cost?.toFixed(4) || '0.0000'}</dd>
                </div>
                <div>
                  <dt className="text-sm font-medium text-gray-500">Processed At</dt>
                  <dd className="mt-1 text-sm text-gray-900">
                    {rfp.processed_at ? new Date(rfp.processed_at).toLocaleString() : 'Not processed yet'}
                  </dd>
                </div>
              </dl>
            </div>

            {rfp.processing_error && (
              <div className="mt-6 bg-red-50 border border-red-200 rounded-md p-4">
                <h4 className="text-sm font-medium text-red-800">Processing Error</h4>
                <p className="mt-1 text-sm text-red-700">{rfp.processing_error}</p>
              </div>
            )}
          </div>
        )}

        {activeTab === 'requirements' && (
          <div className="p-6">
            <h2 className="text-lg font-medium text-gray-900 mb-4">Extracted Requirements</h2>
            {rfp.requirements?.length === 0 ? (
              <p className="text-gray-500 text-center py-8">No requirements extracted yet</p>
            ) : (
              <div className="space-y-4">
                {rfp.requirements?.map((req: any, idx: number) => (
                  <div key={idx} className="border border-gray-200 rounded-lg p-4">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <p className="font-medium text-gray-900">{req.text || req}</p>
                        {req.category && (
                          <div className="flex items-center gap-2 mt-2">
                            <span className="text-xs px-2 py-1 bg-blue-100 text-blue-800 rounded">
                              {req.category}
                            </span>
                            {req.priority && (
                              <span className={`text-xs px-2 py-1 rounded ${
                                req.priority === 'mandatory' 
                                  ? 'bg-red-100 text-red-800' 
                                  : req.priority === 'desirable'
                                  ? 'bg-yellow-100 text-yellow-800'
                                  : 'bg-gray-100 text-gray-800'
                              }`}>
                                {req.priority}
                              </span>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {activeTab === 'risks' && (
          <div className="p-6">
            <h2 className="text-lg font-medium text-gray-900 mb-4">Risks & Issues</h2>
            {rfp.risks?.length === 0 && rfp.ambiguities?.length === 0 ? (
              <p className="text-gray-500 text-center py-8">No risks or ambiguities identified</p>
            ) : (
              <div className="space-y-6">
                {rfp.risks?.length > 0 && (
                  <div>
                    <h3 className="font-medium text-gray-900 mb-3">Identified Risks</h3>
                    <div className="space-y-3">
                      {rfp.risks.map((risk: any, idx: number) => (
                        <div key={idx} className="border-l-4 border-red-400 bg-red-50 p-4 rounded-r-lg">
                          <div className="flex items-center gap-2 mb-1">
                            <span className={`text-xs px-2 py-0.5 rounded font-medium ${
                              risk.severity === 'high' 
                                ? 'bg-red-200 text-red-800' 
                                : risk.severity === 'medium'
                                ? 'bg-yellow-200 text-yellow-800'
                                : 'bg-blue-200 text-blue-800'
                            }`}>
                              {risk.severity?.toUpperCase()}
                            </span>
                            {risk.category && (
                              <span className="text-xs text-gray-500">{risk.category}</span>
                            )}
                          </div>
                          <p className="text-gray-900">{risk.description}</p>
                          {risk.recommendation && (
                            <p className="text-sm text-gray-600 mt-2">
                              <span className="font-medium">Recommendation:</span> {risk.recommendation}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {rfp.ambiguities?.length > 0 && (
                  <div>
                    <h3 className="font-medium text-gray-900 mb-3">Ambiguities</h3>
                    <div className="space-y-3">
                      {rfp.ambiguities.map((ambiguity: string, idx: number) => (
                        <div key={idx} className="border-l-4 border-yellow-400 bg-yellow-50 p-4 rounded-r-lg">
                          <p className="text-gray-900">{ambiguity}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {activeTab === 'compliance' && (
          <div className="p-6">
            <h2 className="text-lg font-medium text-gray-900 mb-4">Compliance Matrix</h2>
            {rfp.compliance_matrix ? (
              <div className="space-y-4">
                {Object.entries(rfp.compliance_matrix).map(([section, reqs]: [string, any]) => (
                  <div key={section} className="border border-gray-200 rounded-lg p-4">
                    <h3 className="font-medium text-gray-900 capitalize mb-2">
                      {section.replace('_', ' ')}
                    </h3>
                    <p className="text-sm text-gray-600">
                      Requirements: {Array.isArray(reqs) ? reqs.join(', ') : reqs}
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-gray-500 text-center py-8">Compliance matrix not generated yet</p>
            )}
          </div>
        )}
      </div>

      {/* Actions */}
      <div className="flex gap-4">
        <Link
          href="/dashboard/proposals/new"
          className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
        >
          <FileText className="h-4 w-4" />
          Create Proposal from this RFP
        </Link>
        <button className="inline-flex items-center gap-2 px-4 py-2 border border-gray-300 text-gray-700 rounded-md hover:bg-gray-50">
          <Download className="h-4 w-4" />
          Download Original
        </button>
      </div>
    </div>
  );
}
