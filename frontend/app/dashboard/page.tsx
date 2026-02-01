'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import {
  FileText,
  Plus,
  Clock,
  CheckCircle,
  AlertTriangle,
  DollarSign,
  TrendingUp,
  Users,
} from 'lucide-react';
import { api } from '../lib/api';
import { Proposal, DashboardStats } from '../types';

export default function DashboardPage() {
  const [stats, setStats] = useState({
    total_proposals: 0,
    proposals_by_status: {},
    pending_reviews: 0,
    total_cost_this_month: 0,
    cost_alert_triggered: false,
    recent_proposals: [],
  });

  const { data: proposals, isLoading } = useQuery({
    queryKey: ['proposals'],
    queryFn: () => api.listProposals(),
  });

  useEffect(() => {
    if (proposals) {
      const byStatus = proposals.reduce((acc: any, p: Proposal) => {
        acc[p.status] = (acc[p.status] || 0) + 1;
        return acc;
      }, {});

      setStats({
        total_proposals: proposals.length,
        proposals_by_status: byStatus,
        pending_reviews: proposals.filter((p: Proposal) => p.status === 'pending_approval').length,
        total_cost_this_month: proposals.reduce((sum: number, p: Proposal) => sum + p.total_cost, 0),
        cost_alert_triggered: false,
        recent_proposals: proposals.slice(0, 5),
      });
    }
  }, [proposals]);

  const statCards = [
    {
      name: 'Total Proposals',
      value: stats.total_proposals,
      icon: FileText,
      color: 'bg-blue-500',
    },
    {
      name: 'Pending Review',
      value: stats.pending_reviews,
      icon: Clock,
      color: 'bg-yellow-500',
    },
    {
      name: 'Approved',
      value: stats.proposals_by_status['approved'] || 0,
      icon: CheckCircle,
      color: 'bg-green-500',
    },
    {
      name: 'Cost This Month',
      value: `$${stats.total_cost_this_month.toFixed(2)}`,
      icon: DollarSign,
      color: 'bg-purple-500',
    },
  ];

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

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
          <p className="text-gray-500 mt-1">Overview of your proposal activities</p>
        </div>
        <Link
          href="/dashboard/proposals/new"
          className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 transition-colors"
        >
          <Plus className="h-4 w-4" />
          New Proposal
        </Link>
      </div>

      {/* Cost Alert */}
      {stats.cost_alert_triggered && (
        <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4 flex items-center gap-3">
          <AlertTriangle className="h-5 w-5 text-yellow-600" />
          <div>
            <p className="text-sm font-medium text-yellow-800">Cost Alert</p>
            <p className="text-xs text-yellow-700">
              Your AI usage costs have exceeded the threshold. Consider optimizing your workflows.
            </p>
          </div>
        </div>
      )}

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {statCards.map((stat) => (
          <div key={stat.name} className="bg-white rounded-lg shadow p-6">
            <div className="flex items-center">
              <div className={`${stat.color} p-3 rounded-lg`}>
                <stat.icon className="h-6 w-6 text-white" />
              </div>
              <div className="ml-4">
                <p className="text-sm font-medium text-gray-500">{stat.name}</p>
                <p className="text-2xl font-semibold text-gray-900">{stat.value}</p>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Recent Proposals */}
      <div className="bg-white rounded-lg shadow">
        <div className="px-6 py-4 border-b border-gray-200 flex justify-between items-center">
          <h2 className="text-lg font-medium text-gray-900">Recent Proposals</h2>
          <Link
            href="/dashboard/proposals"
            className="text-sm text-blue-600 hover:text-blue-700"
          >
            View all
          </Link>
        </div>
        <div className="divide-y divide-gray-200">
          {isLoading ? (
            <div className="p-6 text-center text-gray-500">Loading...</div>
          ) : stats.recent_proposals.length === 0 ? (
            <div className="p-6 text-center text-gray-500">
              No proposals yet. Create your first proposal to get started.
            </div>
          ) : (
            stats.recent_proposals.map((proposal: Proposal) => (
              <div key={proposal.id} className="px-6 py-4 hover:bg-gray-50">
                <div className="flex items-center justify-between">
                  <div className="flex-1 min-w-0">
                    <Link
                      href={`/dashboard/proposals/${proposal.id}`}
                      className="text-sm font-medium text-blue-600 hover:text-blue-700 truncate"
                    >
                      {proposal.title}
                    </Link>
                    <p className="text-sm text-gray-500 mt-1">
                      {proposal.rfp_title} • {proposal.author_name}
                    </p>
                  </div>
                  <div className="flex items-center gap-4">
                    <span
                      className={`px-2 py-1 text-xs font-medium rounded-full ${getStatusBadge(
                        proposal.status
                      )}`}
                    >
                      {proposal.status.replace('_', ' ')}
                    </span>
                    <span className="text-sm text-gray-500">
                      {new Date(proposal.updated_at).toLocaleDateString()}
                    </span>
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Quick Actions */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Link
          href="/dashboard/rfps"
          className="bg-white rounded-lg shadow p-6 hover:shadow-md transition-shadow"
        >
          <div className="flex items-center gap-4">
            <div className="bg-blue-100 p-3 rounded-lg">
              <TrendingUp className="h-6 w-6 text-blue-600" />
            </div>
            <div>
              <h3 className="font-medium text-gray-900">Upload RFP/Requirements</h3>
              <p className="text-sm text-gray-500">Process RFPs or requirements documents</p>
            </div>
          </div>
        </Link>

        <Link
          href="/dashboard/templates"
          className="bg-white rounded-lg shadow p-6 hover:shadow-md transition-shadow"
        >
          <div className="flex items-center gap-4">
            <div className="bg-green-100 p-3 rounded-lg">
              <FileText className="h-6 w-6 text-green-600" />
            </div>
            <div>
              <h3 className="font-medium text-gray-900">Manage Templates</h3>
              <p className="text-sm text-gray-500">Create and edit proposal templates</p>
            </div>
          </div>
        </Link>

        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center gap-4">
            <div className="bg-purple-100 p-3 rounded-lg">
              <Users className="h-6 w-6 text-purple-600" />
            </div>
            <div>
              <h3 className="font-medium text-gray-900">Team Collaboration</h3>
              <p className="text-sm text-gray-500">
                {stats.pending_reviews} proposals pending review
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
