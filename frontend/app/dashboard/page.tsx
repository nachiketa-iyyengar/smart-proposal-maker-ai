'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import {
  FileText,
  Clock,
  CheckCircle,
  AlertCircle,
  Users,
  TrendingUp,
  DollarSign,
  Inbox,
  Eye,
  ThumbsUp,
  ThumbsDown,
  Loader2,
} from 'lucide-react';
import { api } from '../lib/api';

interface Proposal {
  id: string;
  title: string;
  status: string;
  rfp_title: string;
  author_name: string;
  supervisor_name: string;
  created_at: string;
  updated_at: string;
  version: number;
  total_cost: number;
  comments?: Array<{ id: string }>;
}

export default function DashboardPage() {
  const [activeFilter, setActiveFilter] = useState<string>('all');
  
  const { data: currentUser } = useQuery({
    queryKey: ['me'],
    queryFn: () => api.getMe(),
  });

  const { data: proposals, isLoading } = useQuery({
    queryKey: ['proposals'],
    queryFn: () => api.listProposals(),
  });

  const isSupervisor = currentUser?.role === 'supervisor' || currentUser?.role === 'admin';

  // Filter proposals based on user role and active filter
  const filteredProposals = proposals?.filter((p: Proposal) => {
    // If user is author, show their proposals
    // If user is supervisor/admin, show proposals they supervise + all pending
    if (!isSupervisor) {
      return true; // Regular authors see their own (API handles this)
    }
    
    if (activeFilter === 'all') return true;
    if (activeFilter === 'pending') return p.status === 'pending_approval';
    if (activeFilter === 'supervising') return p.supervisor_name === currentUser?.full_name;
    if (activeFilter === 'revision') return p.status === 'revision_needed';
    return true;
  }) || [];

  // Stats
  const stats = {
    total: proposals?.length || 0,
    pendingReview: proposals?.filter((p: Proposal) => p.status === 'pending_approval').length || 0,
    supervising: proposals?.filter((p: Proposal) => p.supervisor_name === currentUser?.full_name).length || 0,
    needsRevision: proposals?.filter((p: Proposal) => p.status === 'revision_needed').length || 0,
  };

  const getStatusBadge = (status: string) => {
    const styles: Record<string, string> = {
      draft: 'bg-gray-100 text-gray-800',
      pending_approval: 'bg-blue-100 text-blue-800',
      approved: 'bg-green-100 text-green-800',
      revision_needed: 'bg-orange-100 text-orange-800',
      locked: 'bg-purple-100 text-purple-800',
    };
    const labels: Record<string, string> = {
      draft: 'Draft',
      pending_approval: 'Pending Review',
      approved: 'Approved',
      revision_needed: 'Needs Revision',
      locked: 'Locked',
    };
    return { style: styles[status] || 'bg-gray-100 text-gray-800', label: labels[status] || status };
  };

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="h-8 w-8 animate-spin text-blue-600" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="text-gray-500 mt-1">
          Welcome back, {currentUser?.full_name}
        </p>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="bg-white rounded-lg shadow p-5">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-blue-100 rounded-lg">
              <FileText className="h-5 w-5 text-blue-600" />
            </div>
            <div>
              <p className="text-sm text-gray-500">Total Proposals</p>
              <p className="text-2xl font-bold text-gray-900">{stats.total}</p>
            </div>
          </div>
        </div>
        
        {isSupervisor && (
          <>
            <div className="bg-white rounded-lg shadow p-5">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-orange-100 rounded-lg">
                  <Inbox className="h-5 w-5 text-orange-600" />
                </div>
                <div>
                  <p className="text-sm text-gray-500">Pending Review</p>
                  <p className="text-2xl font-bold text-gray-900">{stats.pendingReview}</p>
                </div>
              </div>
            </div>
            
            <div className="bg-white rounded-lg shadow p-5">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-purple-100 rounded-lg">
                  <Users className="h-5 w-5 text-purple-600" />
                </div>
                <div>
                  <p className="text-sm text-gray-500">Supervising</p>
                  <p className="text-2xl font-bold text-gray-900">{stats.supervising}</p>
                </div>
              </div>
            </div>
            
            <div className="bg-white rounded-lg shadow p-5">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-red-100 rounded-lg">
                  <AlertCircle className="h-5 w-5 text-red-600" />
                </div>
                <div>
                  <p className="text-sm text-gray-500">Needs Revision</p>
                  <p className="text-2xl font-bold text-gray-900">{stats.needsRevision}</p>
                </div>
              </div>
            </div>
          </>
        )}
        
        {!isSupervisor && (
          <>
            <div className="bg-white rounded-lg shadow p-5">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-blue-100 rounded-lg">
                  <Clock className="h-5 w-5 text-blue-600" />
                </div>
                <div>
                  <p className="text-sm text-gray-500">In Progress</p>
                  <p className="text-2xl font-bold text-gray-900">
                    {proposals?.filter((p: Proposal) => p.status === 'draft').length || 0}
                  </p>
                </div>
              </div>
            </div>
            
            <div className="bg-white rounded-lg shadow p-5">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-green-100 rounded-lg">
                  <CheckCircle className="h-5 w-5 text-green-600" />
                </div>
                <div>
                  <p className="text-sm text-gray-500">Approved</p>
                  <p className="text-2xl font-bold text-gray-900">
                    {proposals?.filter((p: Proposal) => p.status === 'approved').length || 0}
                  </p>
                </div>
              </div>
            </div>
            
            <div className="bg-white rounded-lg shadow p-5">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-yellow-100 rounded-lg">
                  <DollarSign className="h-5 w-5 text-yellow-600" />
                </div>
                <div>
                  <p className="text-sm text-gray-500">Total Cost</p>
                  <p className="text-2xl font-bold text-gray-900">
                    ${proposals?.reduce((acc: number, p: Proposal) => acc + (p.total_cost || 0), 0).toFixed(2) || '0.00'}
                  </p>
                </div>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Supervisor Action Required Section */}
      {isSupervisor && stats.pendingReview > 0 && (
        <div className="bg-gradient-to-r from-orange-50 to-yellow-50 border border-orange-200 rounded-lg p-4">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-orange-100 rounded-full">
              <Eye className="h-5 w-5 text-orange-600" />
            </div>
            <div className="flex-1">
              <h3 className="font-medium text-gray-900">Action Required</h3>
              <p className="text-sm text-gray-600">
                You have {stats.pendingReview} proposal{stats.pendingReview > 1 ? 's' : ''} waiting for your review
              </p>
            </div>
            <Link
              href="/dashboard/proposals"
              className="px-4 py-2 bg-orange-600 text-white rounded-md hover:bg-orange-700 text-sm"
            >
              Review Now
            </Link>
          </div>
        </div>
      )}

      {/* Filters */}
      <div className="flex flex-wrap gap-2">
        <button
          onClick={() => setActiveFilter('all')}
          className={`px-4 py-2 rounded-md text-sm font-medium ${
            activeFilter === 'all'
              ? 'bg-blue-600 text-white'
              : 'bg-white text-gray-700 hover:bg-gray-50 border border-gray-300'
          }`}
        >
          All Proposals
        </button>
        {isSupervisor && (
          <>
            <button
              onClick={() => setActiveFilter('pending')}
              className={`px-4 py-2 rounded-md text-sm font-medium ${
                activeFilter === 'pending'
                  ? 'bg-blue-600 text-white'
                  : 'bg-white text-gray-700 hover:bg-gray-50 border border-gray-300'
              }`}
            >
              Pending Review ({stats.pendingReview})
            </button>
            <button
              onClick={() => setActiveFilter('supervising')}
              className={`px-4 py-2 rounded-md text-sm font-medium ${
                activeFilter === 'supervising'
                  ? 'bg-blue-600 text-white'
                  : 'bg-white text-gray-700 hover:bg-gray-50 border border-gray-300'
              }`}
            >
              Supervising ({stats.supervising})
            </button>
            <button
              onClick={() => setActiveFilter('revision')}
              className={`px-4 py-2 rounded-md text-sm font-medium ${
                activeFilter === 'revision'
                  ? 'bg-blue-600 text-white'
                  : 'bg-white text-gray-700 hover:bg-gray-50 border border-gray-300'
              }`}
            >
              Needs Revision ({stats.needsRevision})
            </button>
          </>
        )}
      </div>

      {/* Proposals Table */}
      <div className="bg-white rounded-lg shadow overflow-hidden">
        <div className="px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-medium text-gray-900">
            {isSupervisor ? 'Proposals' : 'My Proposals'}
          </h2>
        </div>
        
        {filteredProposals.length === 0 ? (
          <div className="text-center py-12">
            <FileText className="h-12 w-12 text-gray-300 mx-auto mb-3" />
            <p className="text-gray-500">No proposals found</p>
            <Link
              href="/dashboard/proposals/new"
              className="text-blue-600 hover:text-blue-700 text-sm mt-2 inline-block"
            >
              Create your first proposal
            </Link>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Proposal
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Status
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Author
                  </th>
                  {isSupervisor && (
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Supervisor
                    </th>
                  )}
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Updated
                  </th>
                  <th className="px-6 py-3 text-right text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {filteredProposals.map((proposal: Proposal) => {
                  const statusBadge = getStatusBadge(proposal.status);
                  return (
                    <tr key={proposal.id} className="hover:bg-gray-50">
                      <td className="px-6 py-4">
                        <div>
                          <Link
                            href={`/dashboard/proposals/${proposal.id}`}
                            className="text-sm font-medium text-blue-600 hover:text-blue-700"
                          >
                            {proposal.title}
                          </Link>
                          <p className="text-xs text-gray-500 mt-0.5">{proposal.rfp_title}</p>
                        </div>
                      </td>
                      <td className="px-6 py-4">
                        <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${statusBadge.style}`}>
                          {statusBadge.label}
                        </span>
                      </td>
                      <td className="px-6 py-4 text-sm text-gray-900">
                        {proposal.author_name}
                      </td>
                      {isSupervisor && (
                        <td className="px-6 py-4 text-sm text-gray-900">
                          {proposal.supervisor_name || '-'}
                        </td>
                      )}
                      <td className="px-6 py-4 text-sm text-gray-500">
                        {new Date(proposal.updated_at).toLocaleDateString()}
                      </td>
                      <td className="px-6 py-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          {/* Quick actions for supervisors */}
                          {isSupervisor && proposal.status === 'pending_approval' && (
                            <>
                              <Link
                                href={`/dashboard/proposals/${proposal.id}`}
                                className="p-1.5 text-green-600 hover:bg-green-50 rounded"
                                title="Approve"
                              >
                                <ThumbsUp className="h-4 w-4" />
                              </Link>
                              <Link
                                href={`/dashboard/proposals/${proposal.id}`}
                                className="p-1.5 text-orange-600 hover:bg-orange-50 rounded"
                                title="Request Revision"
                              >
                                <ThumbsDown className="h-4 w-4" />
                              </Link>
                            </>
                          )}
                          <Link
                            href={`/dashboard/proposals/${proposal.id}`}
                            className="px-3 py-1.5 text-sm text-blue-600 hover:bg-blue-50 rounded-md"
                          >
                            View
                          </Link>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Quick Links */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Link
          href="/dashboard/proposals/new"
          className="bg-white rounded-lg shadow p-6 hover:shadow-md transition-shadow"
        >
          <div className="flex items-center gap-3">
            <div className="p-2 bg-blue-100 rounded-lg">
              <FileText className="h-5 w-5 text-blue-600" />
            </div>
            <div>
              <h3 className="font-medium text-gray-900">Create Proposal</h3>
              <p className="text-sm text-gray-500">Start a new proposal from an RFP</p>
            </div>
          </div>
        </Link>
        
        <Link
          href="/dashboard/templates"
          className="bg-white rounded-lg shadow p-6 hover:shadow-md transition-shadow"
        >
          <div className="flex items-center gap-3">
            <div className="p-2 bg-purple-100 rounded-lg">
              <TrendingUp className="h-5 w-5 text-purple-600" />
            </div>
            <div>
              <h3 className="font-medium text-gray-900">Templates</h3>
              <p className="text-sm text-gray-500">Manage proposal templates</p>
            </div>
          </div>
        </Link>
        
        <Link
          href="/dashboard/rfps"
          className="bg-white rounded-lg shadow p-6 hover:shadow-md transition-shadow"
        >
          <div className="flex items-center gap-3">
            <div className="p-2 bg-green-100 rounded-lg">
              <Inbox className="h-5 w-5 text-green-600" />
            </div>
            <div>
              <h3 className="font-medium text-gray-900">RFPs</h3>
              <p className="text-sm text-gray-500">Upload and manage RFPs</p>
            </div>
          </div>
        </Link>
      </div>
    </div>
  );
}
