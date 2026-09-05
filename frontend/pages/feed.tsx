/**
 * feed.tsx - Live Transaction Feed
 *
 * Real-time view of the recovery pipeline. Polls the backend every
 * 5 seconds and renders each transaction as a card with its status,
 * root cause, and recovery attempt count. Includes filter tabs to
 * narrow the feed by transaction status.
 */

import { useEffect, useState } from 'react'
import { getTransactions } from '../lib/api'
import Link from 'next/link'

export default function Feed() {
  // Transactions currently shown in the feed
  const [transactions, setTransactions] = useState<any[]>([])
  // Loading flag shown while the initial fetch is in progress
  const [loading, setLoading] = useState(true)
  // Active status filter ('all' shows every transaction)
  const [filter, setFilter] = useState<string>('all')

  /**
   * Fetches transactions from the backend, applying the active status
   * filter (if any) and capping results at 50 for the feed.
   */
  const loadTransactions = async () => {
    try {
      setLoading(true)
      const params = filter !== 'all' ? { status: filter } : {}
      const res = await getTransactions({ ...params, limit: 50 })
      setTransactions(res.data.items)
    } catch (error) {
      console.error('Failed to load transactions:', error)
    } finally {
      setLoading(false)
    }
  }

  // Load feed on mount and whenever the filter changes;
  // re-poll the backend every 5 seconds to keep the feed live.
  useEffect(() => {
    loadTransactions()
    // Auto-refresh every 5 seconds
    const interval = setInterval(loadTransactions, 5000)
    return () => clearInterval(interval)
  }, [filter])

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
   * Formats a date string for display (e.g. "Sep 5, 2:30 PM").
   */
  const formatDate = (date: string) => {
    return new Date(date).toLocaleString('en-IN', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    })
  }

  /**
   * Returns the background/border color classes for a transaction
   * card based on its status.
   */
  const getStatusColor = (status: string) => {
    const colors = {
      failed: 'bg-red-50 border-red-200',
      abandoned: 'bg-yellow-50 border-yellow-200',
      recovered: 'bg-green-50 border-green-200',
      exception: 'bg-blue-50 border-blue-200',
    }
    return colors[status as keyof typeof colors] || 'bg-gray-50 border-gray-200'
  }

  /**
   * Maps a transaction status to the corresponding Tailwind badge class.
   */
  const getStatusBadge = (status: string) => {
    const styles = {
      failed: 'badge-danger',
      abandoned: 'badge-warning',
      recovered: 'badge-success',
      exception: 'badge-info',
    }
    return styles[status as keyof typeof styles] || 'badge-gray'
  }

  /**
   * Returns a visual emoji icon representing the diagnosed root cause
   * of a failed transaction.
   */
  const getRootCauseIcon = (cause: string) => {
    const icons = {
      insufficient_funds: '💳',
      auth_failure: '🔐',
      gateway_timeout: '⏱️',
      checkout_abandonment: '🛒',
      risk_flagged: '⚠️',
      unknown: '❓'
    }
    return icons[cause as keyof typeof icons] || '📋'
  }

  return (
    <div className="space-y-6">
      {/* Page header with live indicator */}
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">Live Transaction Feed</h1>
          <p className="mt-1 text-sm text-gray-500">Real-time view of recovery pipeline</p>
        </div>
        {/* Pulsing green dot signals the auto-refresh polling is active */}
        <div className="flex items-center space-x-2">
          <span className="animate-pulse w-2 h-2 bg-green-500 rounded-full"></span>
          <span className="text-sm text-gray-600">Auto-refreshing</span>
        </div>
      </div>

      {/* Filter Tabs - switch the feed between all/failed/abandoned/recovered/exception */}
      <div className="flex space-x-2 border-b border-gray-200">
        {['all', 'failed', 'abandoned', 'recovered', 'exception'].map((status) => (
          <button
            key={status}
            onClick={() => setFilter(status)}
            className={`px-4 py-2 text-sm font-medium border-b-2 transition-colors ${
              filter === status
                ? 'border-primary text-primary'
                : 'border-transparent text-gray-500 hover:text-gray-700'
            }`}
          >
            {status.charAt(0).toUpperCase() + status.slice(1)}
          </button>
        ))}
      </div>

      {/* Transaction Feed - card list of transactions matching the filter */}
      {loading && transactions.length === 0 ? (
        <div className="flex items-center justify-center h-64">
          <div className="text-gray-500">Loading transactions...</div>
        </div>
      ) : (
        <div className="space-y-4">
          {transactions.map((tx) => (
            <div
              key={tx.id}
              className={`border rounded-lg p-4 ${getStatusColor(tx.status)} hover:shadow-md transition-shadow`}
            >
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  {/* Header row: root cause icon + id + status badge */}
                  <div className="flex items-center space-x-3">
                    <span className="text-2xl">{getRootCauseIcon(tx.root_cause)}</span>
                    <div>
                      <div className="flex items-center space-x-2">
                        <span className="font-semibold text-gray-900">
                          Transaction #{tx.id}
                        </span>
                        <span className={`badge ${getStatusBadge(tx.status)}`}>
                          {tx.status}
                        </span>
                      </div>
                      {/* Customer identity and transaction amount */}
                      <div className="mt-1 text-sm text-gray-600">
                        {tx.customer_email} • {formatCurrency(tx.amount)}
                      </div>
                    </div>
                  </div>

                  {/* Key transaction metadata in a responsive grid */}
                  <div className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-2 text-sm">
                    <div>
                      <span className="text-gray-500">Root Cause:</span>
                      <span className="ml-2 font-medium text-gray-900">
                        {tx.root_cause ? tx.root_cause.replace('_', ' ') : 'Pending diagnosis'}
                      </span>
                    </div>
                    <div>
                      <span className="text-gray-500">Order ID:</span>
                      <span className="ml-2 font-mono text-xs text-gray-700">
                        {tx.razorpay_order_id?.substring(0, 20)}...
                      </span>
                    </div>
                    <div>
                      <span className="text-gray-500">Created:</span>
                      <span className="ml-2 text-gray-700">
                        {formatDate(tx.created_at)}
                      </span>
                    </div>
                    {/* Only show attempt count once recovery attempts have begun */}
                    {tx.attempts > 0 && (
                      <div>
                        <span className="text-gray-500">Recovery Attempts:</span>
                        <span className="ml-2 font-medium text-gray-900">
                          {tx.attempts}
                        </span>
                      </div>
                    )}
                  </div>
                </div>

                {/* Link through to the full transaction detail page */}
                <Link
                  href={`/transactions/${tx.id}`}
                  className="btn btn-primary text-sm ml-4"
                >
                  View Details →
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
