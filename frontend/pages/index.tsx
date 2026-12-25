/**
 * index.tsx - Recovery Dashboard (Home Page)
 *
 * Aggregated overview of the payment recovery pipeline.
 * Displays key metrics (total at risk, recovered amount, recovery rate,
 * exceptions) and a table of recent transactions with quick actions
 * to manually trigger the recovery process on individual transactions.
 */

import { useEffect, useState } from 'react'
import { getDashboard, getTransactions, processTransaction, seedData } from '../lib/api'
import type { Role } from '../lib/api'
import Link from 'next/link'

export default function Dashboard({ role }: { role: Role }) {
  // Dashboard aggregate metrics returned by the backend
  const [metrics, setMetrics] = useState<any>(null)
  // Most recent transactions (limited to 10 for the overview table)
  const [transactions, setTransactions] = useState<any[]>([])
  // Loading flag shown to the user while data is being fetched
  const [loading, setLoading] = useState(true)
  // ID of the transaction currently being processed (spinner state)
  const [processing, setProcessing] = useState<number | null>(null)
  // Flag indicating demo seed data is being generated
  const [seeding, setSeeding] = useState(false)

  /**
   * Fetches dashboard metrics and recent transactions in parallel,
   * then updates both state variables.
   */
  const loadData = async () => {
    try {
      setLoading(true)
      const [dashboardRes, transactionsRes] = await Promise.all([
        getDashboard(),
        getTransactions({ limit: 10 })
      ])
      setMetrics(dashboardRes.data.metrics)
      setTransactions(transactionsRes.data.items)
    } catch {
      console.error('Failed to load data.')
    } finally {
      setLoading(false)
    }
  }

  // Load initial dashboard data on component mount
  useEffect(() => {
    loadData()
  }, [])

  /**
   * Triggers the next recovery step for a transaction via the backend,
   * then refreshes the dashboard to reflect the updated status.
   */
  const handleProcess = async (id: number) => {
    try {
      setProcessing(id)
      await processTransaction(id)
      await loadData()
    } catch {
      console.error('Failed to process transaction.')
    } finally {
      setProcessing(null)
    }
  }

  /**
   * Generates 70 curated sample transactions on the backend to seed the
   * dashboard with demo data, then refreshes.
   */
  const handleSeed = async () => {
    try {
      setSeeding(true)
      await seedData(70)
      await loadData()
    } catch {
      console.error('Failed to seed data.')
    } finally {
      setSeeding(false)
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

  // Show a loading indicator while initial data is being fetched
  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-gray-500">Loading dashboard...</div>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Page header with seed data button for demo purposes */}
      <div className="flex justify-between items-center">
        <h1 className="text-3xl font-bold text-gray-900">Recovery Dashboard</h1>
        {role === 'operator' && (
          <button onClick={handleSeed} disabled={seeding} className="btn btn-secondary">
            {seeding ? 'Seeding...' : 'Seed Data'}
          </button>
        )}
      </div>

      {/* Metrics Cards - high-level pipeline health indicators */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {/* Total amount + count of transactions at risk of non-payment */}
        <div className="card">
          <div className="text-sm font-medium text-gray-500">Total at Risk</div>
          <div className="mt-2 text-3xl font-bold text-gray-900">
            {formatCurrency(metrics?.total_at_risk || 0)}
          </div>
          <div className="mt-1 text-sm text-gray-600">
            {metrics?.total_count || 0} transactions
          </div>
        </div>

        {/* Total amount successfully recovered by the agent */}
        <div className="card">
          <div className="text-sm font-medium text-gray-500">Recovered</div>
          <div className="mt-2 text-3xl font-bold text-green-600">
            {formatCurrency(metrics?.recovered_amount || 0)}
          </div>
          <div className="mt-1 text-sm text-gray-600">
            {metrics?.recovered_count || 0} transactions
          </div>
        </div>

        {/* Percentage of at-risk amount that has been recovered */}
        <div className="card">
          <div className="text-sm font-medium text-gray-500">Recovery Rate</div>
          <div className="mt-2 text-3xl font-bold text-primary">
            {metrics?.recovery_rate_pct?.toFixed(1) || 0}%
          </div>
          <div className="mt-1 text-sm text-gray-600">
            By amount
          </div>
        </div>

        {/* Transactions flagged as exceptions escalated for manual review */}
        <div className="card">
          <div className="text-sm font-medium text-gray-500">Exceptions</div>
          <div className="mt-2 text-3xl font-bold text-orange-600">
            {formatCurrency(metrics?.exception_amount || 0)}
          </div>
          <div className="mt-1 text-sm text-gray-600">
            {metrics?.exception_count || 0} escalated
          </div>
        </div>
      </div>

      {/* Recent Transactions - table of latest 10 transactions with actions */}
      <div className="card">
        <div className="flex justify-between items-center mb-4">
          <h2 className="text-xl font-bold text-gray-900">Recent Transactions</h2>
          {/* Link to the full live feed page */}
          <Link href="/feed" className="text-primary hover:text-primary/80 text-sm font-medium">
            View All →
          </Link>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200">
            <thead>
              <tr>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">ID</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Order ID</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Amount</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Customer</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Status</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Root Cause</th>
                <th className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">Actions</th>
              </tr>
            </thead>
            <tbody className="bg-white divide-y divide-gray-200">
              {/* Render one row per transaction */}
              {transactions.map((tx) => (
                <tr key={tx.id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 text-sm text-gray-900">{tx.id}</td>
                  {/* Truncate the Razorpay order ID for compact display */}
                  <td className="px-4 py-3 text-sm font-mono text-gray-600">
                    {tx.razorpay_order_id?.substring(0, 16)}...
                  </td>
                  <td className="px-4 py-3 text-sm font-semibold text-gray-900">
                    {formatCurrency(tx.amount)}
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-600">{tx.customer_email}</td>
                  {/* Colored status badge reflecting transaction state */}
                  <td className="px-4 py-3">
                    <span className={`badge ${getStatusBadge(tx.status)}`}>
                      {tx.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-sm text-gray-600">
                    {tx.root_cause || 'pending'}
                  </td>
                  {/* Per-row quick actions: view details / process next step */}
                  <td className="px-4 py-3 text-sm space-x-2">
                    <Link
                      href={`/transactions/${tx.id}`}
                      className="text-primary hover:text-primary/80 font-medium"
                    >
                      View
                    </Link>
                    {role === 'operator' && (
                      <button
                        onClick={() => handleProcess(tx.id)}
                        disabled={processing === tx.id || tx.status === 'recovered'}
                        className="text-green-600 hover:text-green-800 font-medium disabled:text-gray-400"
                      >
                        {processing === tx.id ? 'Processing...' : 'Process'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
