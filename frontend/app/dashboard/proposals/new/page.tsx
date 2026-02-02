'use client';

import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { useQuery } from '@tanstack/react-query';
import { ChevronLeft, FileText, Upload, UserCheck, Shield } from 'lucide-react';
import Link from 'next/link';
import { api } from '../../../lib/api';

export default function NewProposalPage() {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [title, setTitle] = useState('');
  const [selectedTemplate, setSelectedTemplate] = useState('');
  const [selectedRfp, setSelectedRfp] = useState('');
  const [selectedSupervisor, setSelectedSupervisor] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const { data: templates } = useQuery({
    queryKey: ['templates'],
    queryFn: () => api.listTemplates(),
  });

  const { data: rfps } = useQuery({
    queryKey: ['rfps'],
    queryFn: () => api.listRFPs(),
  });

  const { data: users } = useQuery({
    queryKey: ['users'],
    queryFn: () => api.listUsers(),
  });

  const { data: currentUser } = useQuery({
    queryKey: ['me'],
    queryFn: () => api.getMe(),
  });

  const [error, setError] = useState<string | null>(null);

  // Filter eligible supervisors (supervisor or admin role)
  const eligibleSupervisors = users?.filter(
    (user: any) => user.role === 'supervisor' || user.role === 'admin'
  ) || [];

  // Check if current user is admin
  const isAdmin = currentUser?.role === 'admin';

  const handleSubmit = async () => {
    // Debug: Log all field values
    console.log('Submit check:', { title, selectedTemplate, selectedRfp, selectedSupervisor });
    
    // Check each field individually for better error messages
    const missing: string[] = [];
    if (!title?.trim()) missing.push('Title');
    if (!selectedTemplate) missing.push('Template');
    if (!selectedRfp) missing.push('RFP');
    if (!selectedSupervisor) missing.push('Supervisor');
    
    if (missing.length > 0) {
      setError(`Please select: ${missing.join(', ')}`);
      return;
    }
    
    setIsSubmitting(true);
    setError(null);
    
    try {
      const payload = {
        title: title.trim(),
        template_id: selectedTemplate,
        rfp_id: selectedRfp,
        supervisor_id: selectedSupervisor,
      };
      console.log('Creating proposal with:', payload);
      const proposal = await api.createProposal(payload);
      console.log('Proposal created:', proposal);
      router.push(`/dashboard/proposals/${proposal.id}`);
    } catch (err: any) {
      console.error('Failed to create proposal:', err);
      console.error('Error response:', err.response);
      console.error('Error response data:', err.response?.data);
      
      // Handle different error response formats
      let errorMessage: string = 'Failed to create proposal. Please try again.';
      
      if (err.response?.data) {
        const data = err.response.data;
        console.error('Processing error data:', JSON.stringify(data, null, 2));
        
        if (typeof data.detail === 'string') {
          errorMessage = data.detail;
        } else if (Array.isArray(data.detail)) {
          // Pydantic validation errors
          errorMessage = data.detail.map((e: any) => {
            if (typeof e === 'string') return e;
            if (e && typeof e === 'object') {
              const field = Array.isArray(e.loc) ? e.loc.join('.') : 'field';
              const msg = e.msg || e.message || JSON.stringify(e);
              return `${field}: ${msg}`;
            }
            return String(e);
          }).join('; ');
        } else if (data.detail && typeof data.detail === 'object') {
          errorMessage = JSON.stringify(data.detail);
        } else if (Array.isArray(data)) {
          // Handle case where data itself is the array of errors
          errorMessage = data.map((e: any) => {
            if (typeof e === 'string') return e;
            if (e && typeof e === 'object') {
              const field = Array.isArray(e.loc) ? e.loc.join('.') : 'field';
              const msg = e.msg || e.message || JSON.stringify(e);
              return `${field}: ${msg}`;
            }
            return String(e);
          }).join('; ');
        } else if (data.message) {
          errorMessage = String(data.message);
        } else if (typeof data === 'string') {
          errorMessage = data;
        } else {
          // Fallback: stringify the entire data
          errorMessage = JSON.stringify(data);
        }
      } else if (err.message) {
        errorMessage = String(err.message);
      }
      
      console.error('Final error message:', errorMessage);
      setError(errorMessage);
      setIsSubmitting(false);
    }
  };

  const handleSetMyselfAsSupervisor = () => {
    if (currentUser) {
      setSelectedSupervisor(currentUser.id);
    }
  };

  return (
    <div className="max-w-3xl mx-auto">
      {error && (
        <div className="mb-4 p-4 bg-red-50 border border-red-200 rounded-md text-red-700">
          <p className="font-medium">Error</p>
          <p className="text-sm">{typeof error === 'string' ? error : JSON.stringify(error)}</p>
        </div>
      )}
      {/* Header */}
      <div className="mb-6">
        <Link
          href="/dashboard/proposals"
          className="inline-flex items-center text-sm text-gray-500 hover:text-gray-700"
        >
          <ChevronLeft className="h-4 w-4 mr-1" />
          Back to Proposals
        </Link>
        <h1 className="text-2xl font-bold text-gray-900 mt-4">Create New Proposal</h1>
        <p className="text-gray-500 mt-1">Follow the steps to create a proposal from an RFP or requirements document</p>
      </div>

      {/* Progress */}
      <div className="mb-8">
        <div className="flex items-center">
          {[1, 2, 3, 4].map((s, idx) => (
            <div key={s} className="flex items-center">
              <div
                className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium ${
                  step >= s
                    ? 'bg-blue-600 text-white'
                    : 'bg-gray-200 text-gray-600'
                }`}
              >
                {s}
              </div>
              {idx < 3 && (
                <div
                  className={`w-16 h-1 mx-2 ${
                    step > s ? 'bg-blue-600' : 'bg-gray-200'
                  }`}
                />
              )}
            </div>
          ))}
        </div>
        <div className="flex mt-2 text-sm text-gray-500">
          <span className="w-8 text-center">Info</span>
          <span className="w-16" />
          <span className="w-8 text-center">Template</span>
          <span className="w-16" />
          <span className="w-8 text-center">RFP</span>
          <span className="w-16" />
          <span className="w-8 text-center">Supervisor</span>
        </div>
      </div>

      {/* Step 1: Basic Info */}
      {step === 1 && (
        <div className="bg-white rounded-lg shadow p-6">
          <h2 className="text-lg font-medium text-gray-900 mb-4">Proposal Information</h2>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700">
                Proposal Title *
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Smart City Infrastructure Proposal"
                className="mt-1 block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500 sm:text-sm border px-3 py-2 text-black"
              />
            </div>
            <div className="pt-4 flex justify-end">
              <button
                onClick={() => setStep(2)}
                disabled={!title}
                className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                Next: Select Template
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Step 2: Select Template */}
      {step === 2 && (
        <div className="bg-white rounded-lg shadow p-6">
          <h2 className="text-lg font-medium text-gray-900 mb-4">Select Template</h2>
          <div className="grid grid-cols-1 gap-4">
            {templates?.map((template: any) => (
              <div
                key={template.id}
                onClick={() => setSelectedTemplate(template.id)}
                className={`p-4 border rounded-lg cursor-pointer transition-colors ${
                  selectedTemplate === template.id
                    ? 'border-blue-500 bg-blue-50'
                    : 'border-gray-200 hover:border-blue-300'
                }`}
              >
                <div className="flex items-start">
                  <FileText className="h-5 w-5 text-gray-400 mt-0.5" />
                  <div className="ml-3">
                    <p className="font-medium text-gray-900">{template.name}</p>
                    <p className="text-sm text-gray-500 mt-1">{template.description}</p>
                    {template.is_default && (
                      <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-blue-100 text-blue-800 mt-2">
                        Default
                      </span>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
          <div className="pt-6 flex justify-between">
            <button
              onClick={() => setStep(1)}
              className="px-4 py-2 text-gray-700 border border-gray-300 rounded-md hover:bg-gray-50"
            >
              Back
            </button>
            <button
              onClick={() => setStep(3)}
              disabled={!selectedTemplate}
              className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50"
            >
              Next: Select RFP
            </button>
          </div>
        </div>
      )}

      {/* Step 3: Select RFP */}
      {step === 3 && (
        <div className="bg-white rounded-lg shadow p-6">
          <h2 className="text-lg font-medium text-gray-900 mb-4">Select RFP or Requirements Document</h2>
          
          {rfps?.length === 0 ? (
            <div className="text-center py-8">
              <Upload className="h-12 w-12 text-gray-300 mx-auto mb-3" />
              <p className="text-gray-500 mb-4">No RFPs uploaded yet</p>
              <Link
                href="/dashboard/rfps"
                className="inline-flex items-center px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700"
              >
                <Upload className="h-4 w-4 mr-2" />
                Upload RFP or Requirements
              </Link>
            </div>
          ) : (
            <>
              <div className="grid grid-cols-1 gap-4">
                {rfps?.map((rfp: any) => (
                  <div
                    key={rfp.id}
                    onClick={() => setSelectedRfp(rfp.id)}
                    className={`p-4 border rounded-lg cursor-pointer transition-colors ${
                      selectedRfp === rfp.id
                        ? 'border-blue-500 bg-blue-50'
                        : 'border-gray-200 hover:border-blue-300'
                    }`}
                  >
                    <div className="flex items-start">
                      <FileText className="h-5 w-5 text-gray-400 mt-0.5" />
                      <div className="ml-3 flex-1">
                        <p className="font-medium text-gray-900">{rfp.title}</p>
                        <p className="text-sm text-gray-500 mt-1">
                          {rfp.customer_name && `Customer: ${rfp.customer_name} • `}
                          Status: {rfp.processing_status}
                        </p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
              <div className="pt-6 flex justify-between">
                <button
                  onClick={() => setStep(2)}
                  className="px-4 py-2 text-gray-700 border border-gray-300 rounded-md hover:bg-gray-50"
                >
                  Back
                </button>
                <button
                  onClick={() => setStep(4)}
                  disabled={!selectedRfp}
                  className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50"
                >
                  Next: Select Supervisor
                </button>
              </div>
            </>
          )}
        </div>
      )}

      {/* Step 4: Select Supervisor */}
      {step === 4 && (
        <div className="bg-white rounded-lg shadow p-6">
          <h2 className="text-lg font-medium text-gray-900 mb-2">Select Supervisor *</h2>
          <p className="text-sm text-gray-500 mb-4">
            A supervisor is required to review and approve this proposal before submission.
          </p>

          {/* Admin: Set myself as supervisor option */}
          {isAdmin && (
            <div className="mb-6 p-4 bg-blue-50 border border-blue-200 rounded-lg">
              <div className="flex items-start gap-3">
                <Shield className="h-5 w-5 text-blue-600 mt-0.5" />
                <div>
                  <p className="font-medium text-blue-900">Admin Option</p>
                  <p className="text-sm text-blue-700 mb-3">
                    If no external review is needed, you can set yourself as the supervisor.
                  </p>
                  <button
                    onClick={handleSetMyselfAsSupervisor}
                    className="px-3 py-1.5 bg-blue-600 text-white text-sm rounded hover:bg-blue-700"
                  >
                    Set Myself as Supervisor
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Supervisor selection */}
          <div className="space-y-3">
            {eligibleSupervisors.length === 0 ? (
              <div className="text-center py-8 border border-dashed border-gray-300 rounded-lg">
                <UserCheck className="h-10 w-10 text-gray-300 mx-auto mb-2" />
                <p className="text-gray-500">No eligible supervisors found</p>
                <p className="text-sm text-gray-400 mt-1">
                  Supervisors must have &quot;supervisor&quot; or &quot;admin&quot; role
                </p>
              </div>
            ) : (
              eligibleSupervisors.map((user: any) => (
                <div
                  key={user.id}
                  onClick={() => setSelectedSupervisor(user.id)}
                  className={`p-4 border rounded-lg cursor-pointer transition-colors ${
                    selectedSupervisor === user.id
                      ? 'border-blue-500 bg-blue-50'
                      : 'border-gray-200 hover:border-blue-300'
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium ${
                      selectedSupervisor === user.id
                        ? 'bg-blue-600 text-white'
                        : 'bg-gray-200 text-gray-600'
                    }`}>
                      {user.full_name.charAt(0).toUpperCase()}
                    </div>
                    <div className="flex-1">
                      <div className="flex items-center gap-2">
                        <p className="font-medium text-gray-900">{user.full_name}</p>
                        {user.id === currentUser?.id && (
                          <span className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded">
                            You
                          </span>
                        )}
                      </div>
                      <p className="text-sm text-gray-500">{user.email}</p>
                    </div>
                    <span className={`text-xs px-2 py-1 rounded ${
                      user.role === 'admin'
                        ? 'bg-purple-100 text-purple-800'
                        : 'bg-green-100 text-green-800'
                    }`}>
                      {user.role}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="pt-6 flex justify-between">
            <button
              onClick={() => setStep(3)}
              className="px-4 py-2 text-gray-700 border border-gray-300 rounded-md hover:bg-gray-50"
            >
              Back
            </button>
            <button
              onClick={handleSubmit}
              disabled={!selectedSupervisor || isSubmitting}
              className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 disabled:opacity-50"
            >
              {isSubmitting ? 'Creating...' : 'Create Proposal'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
