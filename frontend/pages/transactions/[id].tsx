/**
 * [id].tsx - Transaction Detail View
 *
 * Dynamic route (/transactions/:id) showing a single transaction's
 * full details, the history of recovery actions taken by the AI agent,
 * and the complete audit trail of every event. Users can advance the
 * recovery pipeline ("Process Next Step") or simulate a recovery.
 */

import { useEffect, useState } from 'react'
import { useRouter } from 'next/router'
import { getTransactionDetails, processTransaction, markRecovered } from '../../lib/api'
import type { Role } from '../../lib/api'
import Link from 'next/link'

export default function TransactionDetail({ role }: { role: Role }) {
  const router = useRouter()
  // Transaction id parsed from the URL path segment
  const { id } = router.query
  // Full API response: { transaction, actions, audit_log }
  const [data, setData] = useState<any>(null)
  // Loading flag shown while details are fetched
  const [loading, setLoading] = useState(true)
  // Flag indicating a recovery step is currently being executed
  const [processing, setProcessing] = useState(false)

  /**
   * Fetches full transaction details (transaction, actions, audit log)
   * from the backend and stores them in state.
   */
  const loadData = async () => {
    if (!id) return
    try {
      setLoading(true)
      const res = await getTransactionDetails(Number(id))
      setData(res.data)
    } catch {
      console.error('Failed to load transaction.')
    } finally {
      setLoading(false)
    }
  }

  // Reload details whenever the URL id segment changes
  useEffect(() => {
    if (id) {
      loadData()
    }
  }, [id])

  /**
   * Advances the AI recovery pipeline by one step for this transaction,
   * then refreshes the page data to reflect any status/action updates.
   */
  const handleProcess = async () => {
    try {
      setProcessing(true)
      await processTransaction(Number(id))
      await loadData()
    } catch {
      console.error('Failed to process transaction.')
    } finally {
      setProcessing(false)
    }
  }

  /**
   * Manually marks the transaction as recovered (simulates the agent
   * completing the recovery), then refreshes the page data.
   */
  const handleMarkRecovered = async () => {
    try {
      await markRecovered(Number(id))
      await loadData()
    } catch {
      console.error('Failed to mark transaction recovered.')
    }
  }

  /**
   * Formats a numeric amount as Indian Rupees (INR) with no decimals.
   */
  const formatCurrency = (amount: number) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 0
    }).format(amount)
  }

  /**
   * Formats a date string with full precision including seconds.
   */
  const formatDate = (date: string) => {
    return new Date(date).toLocaleString('en-IN', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit'
    })
  }

  /**
   * Maps a status string to the corresponding Tailwind badge class.
   * Covers transaction statuses and recovery action statuses.
   */
  const getStatusBadge = (status: string) => {
    const styles = {
      failed: 'badge-danger',
      abandoned: 'badge-warning',
      recovered: 'badge-success',
      exception: 'badge-info',
      pending: 'badge-gray',
      sent: 'badge-success',
      succeeded: 'badge-success',
    }
    return styles[status as keyof typeof styles] || 'badge-gray'
  }

  /**
   * Maps an audit event actor to a colored badge for visual distinction.
   * The agent (AI) is purple, the system blue, guardrails orange,
   * and end users green.
   */
  const getActorBadge = (actor: string) => {
    const styles = {
      agent: 'bg-purple-100 text-purple-800',
      system: 'bg-blue-100 text-blue-800',
      guardrail: 'bg-orange-100 text-orange-800',
      user: 'bg-green-100 text-green-800',
    }
    return styles[actor as keyof typeof styles] || 'bg-gray-100 text-gray-800'
  }

  // Initial loading state
  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-gray-500">Loading transaction details...</div>
      </div>
    )
  }

  // Fallback when no transaction data is found / the id is invalid
  if (!data) {
    return (
      <div className="text-center py-12">
        <p className="text-gray-500">Transaction not found</p>
        <Link href="/" className="text-primary hover:text-primary/80 mt-4 inline-block">
          ← Back to Dashboard
        </Link>
      </div>
    )
  }

  const { transaction, actions, audit_log } = data

  return (
    <div className="space-y-6">
      {/* Header row: back link, transaction id with status badge, and actions */}
      <div className="flex items-center justify-between">
        <div className="flex items-center space-x-4">
          <Link href="/feed" className="text-gray-400 hover:text-gray-600">
            ← Back
          </Link>
          <h1 className="text-3xl font-bold text-gray-900">
            Transaction #{transaction.id}
          </h1>
          <span className={`badge ${getStatusBadge(transaction.status)}`}>
            {transaction.status}
          </span>
        </div>
        {/* Recovery controls - hidden once the transaction is recovered */}
        <div className="flex space-x-2">
          {role === 'operator' && transaction.status !== 'recovered' && (
            <>
              <button
                onClick={handleProcess}
                disabled={processing}
                className="btn btn-primary"
              >
                {processing ? 'Processing...' : 'Process Next Step'}
              </button>
              <button
                onClick={handleMarkRecovered}
                className="btn btn-secondary"
              >
                Simulate Recovery
              </button>
            </>
          )}
        </div>
      </div>

      {/* Transaction Details Card - key info about the transaction */}
      <div className="card">
        <h2 className="text-xl font-bold text-gray-900 mb-4">Transaction Details</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <span className="text-sm text-gray-500">Razorpay Order ID</span>
            <p className="font-mono text-sm text-gray-900 mt-1">{transaction.razorpay_order_id}</p>
          </div>
          <div>
            <span className="text-sm text-gray-500">Amount</span>
            <p className="text-lg font-bold text-gray-900 mt-1">{formatCurrency(transaction.amount)}</p>
          </div>
          <div>
            <span className="text-sm text-gray-500">Customer Email</span>
            <p className="text-sm text-gray-900 mt-1">{transaction.customer_email}</p>
          </div>
          <div>
            <span className="text-sm text-gray-500">Customer Phone</span>
            <p className="text-sm text-gray-900 mt-1">{transaction.customer_phone}</p>
          </div>
          <div>
            <span className="text-sm text-gray-500">Root Cause</span>
            <p className="text-sm font-medium text-gray-900 mt-1">
              {transaction.root_cause ? transaction.root_cause.replace('_', ' ') : 'Not yet diagnosed'}
            </p>
          </div>
          <div>
            <span className="text-sm text-gray-500">Created At</span>
            <p className="text-sm text-gray-900 mt-1">{formatDate(transaction.created_at)}</p>
          </div>
          {/* Technical failure reason is shown in a highlighted red panel */}
          {transaction.failure_reason && (
            <div className="md:col-span-2">
              <span className="text-sm text-gray-500">Failure Reason</span>
              <p className="text-sm text-red-700 mt-1 bg-red-50 p-2 rounded">{transaction.failure_reason}</p>
            </div>
          )}
        </div>
      </div>

      {/* Actions Taken - chronological list of recovery attempts by the agent */}
      {actions && actions.length > 0 && (
        <div className="card">
          <h2 className="text-xl font-bold text-gray-900 mb-4">Recovery Actions</h2>
          <div className="space-y-3">
            {actions.map((action: any, idx: number) => (
              <div key={action.id} className="border-l-4 border-primary pl-4 py-2">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    {/* Attempt header: attempt number, action type, status badge */}
                    <div className="flex items-center space-x-2">
                      <span className="font-semibold text-gray-900">
                        Attempt #{action.attempt_number}: {action.action_type}
                      </span>
                      <span className={`badge ${getStatusBadge(action.status)}`}>
                        {action.status}
                      </span>
                    </div>
                    {/* AI reasoning behind this recovery action */}
                    <p className="text-sm text-gray-600 mt-1">{action.reasoning}</p>
                    {/* When the action was executed */}
                    {action.executed_at && (
                      <p className="text-xs text-gray-500 mt-1">
                        Executed: {formatDate(action.executed_at)}
                      </p>
                    )}
                    {/* Link out to the Razorpay payment link if one was generated */}
                    {action.razorpay_link_url && (
                      <div className="mt-2">
                        <a
                          href={action.razorpay_link_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="text-sm text-primary hover:text-primary/80 font-medium"
                        >
                          View Payment Link →
                        </a>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Audit Trail - chronological event log with actor badges */}
      <div className="card">
        <h2 className="text-xl font-bold text-gray-900 mb-4">Audit Trail</h2>
        <div className="space-y-2">
          {audit_log && audit_log.length > 0 ? (
            audit_log.map((log: any) => (
              <div key={log.id} className="flex items-start space-x-3 text-sm py-2 border-b border-gray-100 last:border-0">
                {/* Badge indicating who/what caused the event */}
                <span className={`badge ${getActorBadge(log.actor)} flex-shrink-0`}>
                  {log.actor}
                </span>
                <div className="flex-1">
                  <div className="font-medium text-gray-900">{log.event}</div>
                  {/* Pretty-print any structured detail payload */}
                  {log.detail_json && (
                    <pre className="text-xs text-gray-600 mt-1 bg-gray-50 p-2 rounded overflow-x-auto">
                      {JSON.stringify(log.detail_json, null, 2)}
                    </pre>
                  )}
                </div>
                <span className="text-xs text-gray-500 flex-shrink-0">
                  {formatDate(log.created_at)}
                </span>
              </div>
            ))
          ) : (
            <p className="text-gray-500 text-sm">No audit logs yet</p>
          )}
        </div>
      </div>
    </div>
  )
}
