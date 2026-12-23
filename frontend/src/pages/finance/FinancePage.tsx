import { WorkflowNotice } from '../../components/shared/WorkflowNotice';
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query';
import { isAxiosError } from 'axios';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';

import { labelledAmount, useBusinessPolicy } from '../../api/businessPolicy';
import { downloadProtectedBlob } from '../../api/fileUrls';
import { formatApiError } from '../../api/errors';
import {
  createPayment,
  getBudgetSummary,
  getInvoice,
  getInvoiceAttachment,
  listInvoices,
  updateInvoice,
  uploadInvoiceAttachment,
  type InvoiceRecord,
  type PaymentCreatePayload
} from '../../api/finance';
import { businessDate } from '../../businessDate';
import { DataState } from '../../components/shared/DataState';
import { Button } from '../../components/shared/Button';
import { EmptyState } from '../../components/shared/EmptyState';
import { HelpTooltip } from '../../components/help/HelpTooltip';
import { PageGuide } from '../../components/help/PageGuide';
import { useAuth } from '../../context/useAuth';
import { FinancePicker } from './FinancePicker';
import { InvoiceForm } from './InvoiceForm';
import { PdfRecordActions } from '../../components/shared/PdfDocumentActions';
import { useDebouncedSearch } from '../../useDebouncedSearch';
import { recordGuides, recordHelp } from '../../guidance/content/records';

const pageSize = 25;
const invoiceIdPattern = /^[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}$/i;
const actionClass = 'button-secondary';
const submitClass =
  'rounded-md bg-brand-600 px-3 py-2 text-sm font-medium text-white disabled:opacity-50';
const paymentRejectedCodes = new Set([
  'VALIDATION_ERROR',
  'INVOICE_NOT_APPROVED',
  'INVOICE_ALREADY_PAID',
  'PAYMENT_EXCEEDS_BALANCE'
]);

export function FinancePage() {
  const { user } = useAuth();
  const policy = useBusinessPolicy();
  const currency = policy.data?.business_currency;
  const [params, setParams] = useSearchParams();
  const requestedInvoiceId = params.get('invoiceId');
  const invoiceId = requestedInvoiceId && invoiceIdPattern.test(requestedInvoiceId) ? requestedInvoiceId : null;
  const [projectId, setProjectId] = useState('');
  const [pickerReset, setPickerReset] = useState(0);
  const clearButton = useRef<HTMLButtonElement>(null);
  // The supplier directory is company-wide. Project finance readers only get scoped invoices.
  const canFilterBySupplier = user?.role === 'managing_director' || user?.role === 'operations_director';
  const [supplierSelection, setSupplierId] = useState('');
  const supplierId = canFilterBySupplier ? supplierSelection : '';
  const [status, setStatus] = useState('');
  const [paymentStatus, setPaymentStatus] = useState<'' | 'unpaid' | 'partial' | 'paid'>('');
  const [invoiceSearchInput, setInvoiceSearchInput] = useState('');
  const invoiceSearch = useDebouncedSearch(invoiceSearchInput);
  const [invoiceDateFrom, setInvoiceDateFrom] = useState('');
  const [invoiceDateTo, setInvoiceDateTo] = useState('');
  const [invoiceSort, setInvoiceSort] = useState<'invoice_date_desc' | 'invoice_date_asc'>(
    'invoice_date_desc'
  );
  const [page, setPage] = useState(0);
  const [creating, setCreating] = useState(false);
  const queryClient = useQueryClient();
  const invoices = useQuery({
    queryKey: [
      'invoices', 'list', user?.id, projectId, supplierId, status, paymentStatus,
      invoiceSearch, invoiceDateFrom, invoiceDateTo, invoiceSort, page
    ],
    queryFn: () =>
      listInvoices({
        project_id: projectId || undefined,
        status: status || undefined,
        search: invoiceSearch || undefined,
        supplier_id: supplierId || undefined,
        invoice_date_from: invoiceDateFrom || undefined,
        invoice_date_to: invoiceDateTo || undefined,
        payment_status: paymentStatus || undefined,
        sort: invoiceSort,
        limit: pageSize,
        offset: page * pageSize
      }),
    placeholderData: keepPreviousData
  });
  const hasInvoiceFilters = Boolean(
    projectId || supplierId || status || paymentStatus || invoiceSearchInput.trim() ||
    invoiceDateFrom || invoiceDateTo || invoiceSort !== 'invoice_date_desc'
  );
  const clearInvoiceFilters = () => {
    // Reset the pickers' local searches and option pages as well as the invoice query.
    setPickerReset((version) => version + 1);
    setProjectId('');
    setSupplierId('');
    setStatus('');
    setPaymentStatus('');
    setInvoiceSearchInput('');
    setInvoiceDateFrom('');
    setInvoiceDateTo('');
    setInvoiceSort('invoice_date_desc');
    setPage(0);
    clearButton.current?.focus();
  };
  const budget = useQuery({
    queryKey: ['finance', 'budget', projectId, user?.id],
    queryFn: () => getBudgetSummary(projectId),
    enabled: Boolean(projectId)
  });
  const detail = useQuery({
    queryKey: ['invoice-detail', invoiceId, user?.id],
    queryFn: () => getInvoice(invoiceId!),
    enabled: Boolean(invoiceId)
  });
  const detailStatus = isAxiosError(detail.error) ? detail.error.response?.status : undefined;
  const detailDenied = detailStatus === 403 || detailStatus === 404;

  const invoiceOpener = useRef<HTMLButtonElement | null>(null);
  const invoicePanel = useRef<HTMLDivElement>(null);
  const register = useRef<HTMLDivElement>(null);

  function revealInvoice() {
    invoicePanel.current?.focus({ preventScroll: true });
    invoicePanel.current?.scrollIntoView({ block: 'start' });
  }

  useEffect(() => {
    const opener = invoiceOpener.current;
    if (!opener) return;
    if (invoiceId) {
      revealInvoice();
    } else {
      invoiceOpener.current = null;
      const target = opener.isConnected ? opener : register.current;
      target?.focus({ preventScroll: true });
      target?.scrollIntoView({ block: 'center', inline: 'nearest' });
    }
  }, [invoiceId]);

  function focus(id?: string) {
    setParams((current) => {
      const next = new URLSearchParams(current);
      if (id) next.set('invoiceId', id);
      else next.delete('invoiceId');
      return next;
    });
  }

  function refresh(invoice: InvoiceRecord) {
    queryClient.setQueryData(['invoice-detail', invoice.id, user?.id], invoice);
    void queryClient.invalidateQueries({ queryKey: ['invoices'] });
    void queryClient.invalidateQueries({ queryKey: ['approvals'] });
    void queryClient.invalidateQueries({ queryKey: ['finance', 'budget', invoice.project_id] });
    void queryClient.invalidateQueries({ queryKey: ['analytics'] });
  }

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-theme-text-primary">Invoices and payments</h1>
        <PageGuide guide={recordGuides.finance} steps={['find', budget.isSuccess && 'budget',
          invoices.isSuccess && !invoices.isPlaceholderData && invoices.data.items.length > 0 && 'detail']} />
      </div>
      <WorkflowNotice stage="Read-only finance"
        blockedReason="Finance is read-only under the current role policy. Invoice changes and payments are disabled."
        resolution="Use the approved finance process to request a correction." />
      {currency && <p className="text-sm">Operating currency {currency}</p>}
      {policy.isError && <p role="status">Currency information is unavailable.</p>}
      {creating && (
        <InvoiceForm
          currency={currency}
          onCancel={() => setCreating(false)}
          onSaved={(invoice) => {
            refresh(invoice);
            setCreating(false);
            focus(invoice.id);
          }}
        />
      )}
      <div className="rounded-lg border border-theme-border bg-theme-card p-4">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          <FinancePicker
            key={`project-${pickerReset}`}
            kind="project"
            label="Project filter"
            value={projectId}
            onChange={(id) => {
              setProjectId(id);
              setPage(0);
            }}
          />
          {canFilterBySupplier && (
            <FinancePicker
              key={`supplier-${pickerReset}`}
              kind="supplier"
              label="Supplier filter"
              emptyLabel="All suppliers"
              value={supplierId}
              onChange={(id) => {
                setSupplierId(id);
                setPage(0);
              }}
            />
          )}
          <label className="block text-sm" htmlFor="invoice-number-search">
            Search invoice number
            <input id="invoice-number-search" type="search" maxLength={100}
              className="form-field mt-1 w-full" value={invoiceSearchInput}
              onChange={(event) => { setInvoiceSearchInput(event.target.value); setPage(0); }} />
          </label>
          <label className="block text-sm" htmlFor="invoice-date-from">
            Invoice date from
            <input id="invoice-date-from" type="date" className="form-field mt-1 w-full"
              value={invoiceDateFrom}
              onChange={(event) => { setInvoiceDateFrom(event.target.value); setPage(0); }} />
          </label>
          <label className="block text-sm" htmlFor="invoice-date-to">
            Invoice date to
            <input id="invoice-date-to" type="date" className="form-field mt-1 w-full"
              value={invoiceDateTo}
              onChange={(event) => { setInvoiceDateTo(event.target.value); setPage(0); }} />
          </label>
          <div>
            <label className="block text-sm" htmlFor="invoice-status-filter">
              Invoice lifecycle status
            </label>
            <select
              id="invoice-status-filter"
              className="form-field mt-1 w-full"
              value={status}
              onChange={(event) => { setStatus(event.target.value); setPage(0); }}
            >
              <option value="">All statuses</option>
              <option value="draft">Draft</option>
              <option value="submitted">Submitted</option>
              <option value="approved">Approved</option>
              <option value="rejected">Rejected</option>
            </select>
          </div>
          <div>
            <label className="block text-sm" htmlFor="invoice-payment-status-filter">
              Payment status
            </label>
            <select id="invoice-payment-status-filter" className="form-field mt-1 w-full"
              value={paymentStatus}
              onChange={(event) => {
                const value = event.target.value;
                setPaymentStatus(
                  value === 'unpaid' || value === 'partial' || value === 'paid' ? value : ''
                );
                setPage(0);
              }}>
              <option value="">Any payment status</option>
              <option value="unpaid">Unpaid</option>
              <option value="partial">Partially paid</option>
              <option value="paid">Paid</option>
            </select>
          </div>
          <div>
            <label className="block text-sm" htmlFor="invoice-sort">
              Sort invoices
            </label>
            <select id="invoice-sort" className="form-field mt-1 w-full" value={invoiceSort}
              onChange={(event) => {
                setInvoiceSort(event.target.value as typeof invoiceSort);
                setPage(0);
              }}>
              <option value="invoice_date_desc">Invoice date, newest first</option>
              <option value="invoice_date_asc">Invoice date, oldest first</option>
            </select>
          </div>
          <div className="flex items-end">
            <Button ref={clearButton} variant="secondary" onClick={clearInvoiceFilters}>
              Clear invoice filters
            </Button>
          </div>
        </div>
        {projectId && (
          <div className="mt-4 border-t border-theme-border pt-3">
            <div className="flex items-center gap-1">
              <h3 className="font-semibold">Project budget and billable invoices</h3>
              <HelpTooltip topic={recordHelp.billableInvoices} reserve authorized={budget.isSuccess} />
            </div>
            {budget.isPending && <p role="status">Loading budget summary…</p>}
            {budget.isError && (
              <p role="alert">
                {formatApiError(budget.error, 'Unable to load project budget.')}{' '}
                <button type="button" className="underline" onClick={() => void budget.refetch()}>
                  Retry budget
                </button>
              </p>
            )}
            {budget.data && (
              <dl className="mt-2 grid grid-cols-2 gap-2 text-sm lg:grid-cols-4">
                {(
                  [
                    ['Project budget', budget.data.budget_amount],
                    ['Billable invoices', budget.data.invoiced_total],
                    ['Recorded payments', budget.data.paid_total],
                    ['Remaining budget', budget.data.remaining_budget]
                  ] as const
                ).map(([label, value]) => (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd className="font-semibold">{labelledAmount(value, currency)}</dd>
                  </div>
                ))}
              </dl>
            )}
          </div>
        )}
      </div>
      {requestedInvoiceId && !invoiceId && (
        <DataState status="notFound"
          action={<button type="button" className={actionClass} onClick={() => focus()}>Back to invoices</button>} />
      )}
      {invoiceId && (
        <div
          ref={invoicePanel}
          tabIndex={-1}
          className="scroll-mt-20 rounded-lg border border-theme-border bg-theme-card p-4"
          aria-label="Invoice details"
          role="region"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semibold">{(!detailDenied && detail.data?.invoice_number) || 'Invoice details'}</h3>
            <button type="button" className={actionClass} onClick={() => focus()}>
              Close invoice details
            </button>
          </div>
          {detail.isPending && <p role="status">Loading invoice…</p>}
          {detail.isFetching && detail.data && <p role="status">Refreshing invoice details…</p>}
          {detailDenied && <DataState status={detailStatus === 403 ? 'forbidden' : 'notFound'} />}
          {detail.isError && !detailDenied && (
            <p role="alert">
              {formatApiError(detail.error, 'Unable to open invoice.')}{' '}
              <button type="button" className="underline" onClick={() => void detail.refetch()}>
                Retry details
              </button>
            </p>
          )}
          {detail.isError && !detailDenied && detail.data && (
            <p className="text-sm">Showing the last loaded invoice details.</p>
          )}
          {!detailDenied && detail.data && (
            <InvoiceDetails
              currency={currency}
              key={`${user?.id}:${invoiceId}`}
              invoice={detail.data}
              canExport={detail.isSuccess}
              refresh={refresh}
              reload={() => void detail.refetch()}
            />
          )}
        </div>
      )}
      <div className="rounded-lg border border-theme-border bg-theme-card p-4">
        {invoices.isPending && <p role="status">Loading invoices…</p>}
        {invoices.isError && (
          <p role="alert">
            {formatApiError(invoices.error, 'Unable to load invoices.')}{' '}
            <button type="button" className="underline" onClick={() => void invoices.refetch()}>
              Retry invoices
            </button>
          </p>
        )}
        {invoices.isFetching && invoices.data && <p role="status">Refreshing invoice list…</p>}
        {invoices.isError && invoices.data && (
          <p className="text-sm">Showing the last loaded invoices.</p>
        )}
        {invoices.data && (
          <>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm text-theme-text-muted">Export contains this page only.</p>
              <Button variant="secondary" disabled={!invoices.isSuccess || invoices.isFetching ||
                invoices.data.items.length === 0}
                onClick={() => downloadInvoiceCsv(invoices.data!.items, currency)}>
                Export current page (CSV)
              </Button>
            </div>
            {invoices.data.items.length ? (
              <div className="overflow-x-auto" role="region" aria-label="Invoice register" tabIndex={0} ref={register}>
                <table className="w-full text-left text-sm">
                  <caption className="mb-2 text-left font-semibold">Invoice register</caption>
                  <thead className="bg-theme-main">
                    <tr>
                      {[
                        'Invoice', 'Invoice date', 'Project', 'Supplier', 'Total', 'Outstanding',
                        'Invoice status', 'Payment status'
                      ].map(
                        (heading) => (
                          <th key={heading} scope="col" className="p-2">
                            {heading}
                          </th>
                        )
                      )}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-theme-border">
                    {invoices.data.items.map((invoice) => (
                      <tr key={invoice.id}>
                        <td className="p-2">
                          <button
                            type="button"
                            className="min-h-11 font-semibold text-brand-600 hover:underline md:min-h-10"
                            onClick={(event) => {
                              invoiceOpener.current = event.currentTarget;
                              if (invoice.id === invoiceId) revealInvoice();
                              else focus(invoice.id);
                            }}
                          >
                            {invoice.invoice_number}
                          </button>
                        </td>
                        <td className="p-2 whitespace-nowrap">{invoice.invoice_date}</td>
                        <td className="p-2">{invoice.project_name || '—'}</td>
                        <td className="p-2">{invoice.supplier_name || '—'}</td>
                        <td className="p-2">{labelledAmount(invoice.total_amount, currency)}</td>
                        <td className="p-2">{labelledAmount(invoice.outstanding_amount, currency)}</td>
                        <td className="p-2 capitalize">{invoice.status}</td>
                        <td className="p-2 capitalize">{invoice.payment_status}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState title="No invoices on this page"
                description={hasInvoiceFilters
                  ? 'Clear the filters to check for other invoices.'
                  : 'Recorded invoices available to your account will appear here.'}
                action={hasInvoiceFilters && !invoices.isError && (
                  <Button variant="primary" onClick={clearInvoiceFilters}>
                    Clear filters
                  </Button>
                )} />
            )}
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-sm">
              <span>{invoices.data.total} matching invoices</span>
              <div className="flex gap-2">
                <button
                  className={actionClass}
                  type="button"
                  disabled={!page || invoices.isFetching}
                  onClick={() => setPage(page - 1)}
                >
                  Previous invoices
                </button>
                <button
                  className={actionClass}
                  type="button"
                  disabled={(page + 1) * pageSize >= invoices.data.total || invoices.isFetching}
                  onClick={() => setPage(page + 1)}
                >
                  Next invoices
                </button>
              </div>
            </div>
          </>
        )}
      </div>
    </section>
  );
}

function downloadInvoiceCsv(invoices: InvoiceRecord[], currency: string | undefined) {
  const rows: (string | null | undefined)[][] = [
    [
      'Invoice number', 'Invoice date', 'Project', 'Supplier', 'Invoice status',
      'Payment status', 'Currency', 'Total', 'Paid', 'Outstanding'
    ],
    ...invoices.map((invoice) => [
      invoice.invoice_number,
      invoice.invoice_date,
      invoice.project_name,
      invoice.supplier_name,
      invoice.status,
      invoice.payment_status,
      currency,
      invoice.total_amount,
      invoice.paid_total,
      invoice.outstanding_amount
    ])
  ];
  const body = `\uFEFF${rows.map((row) => row.map(csvCell).join(',')).join('\r\n')}`;
  const url = URL.createObjectURL(new Blob([body], { type: 'text/csv;charset=utf-8' }));
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = 'garrisons-invoices-current-page.csv';
  anchor.click();
  window.setTimeout(() => URL.revokeObjectURL(url), 0);
}

function csvCell(value: string | null | undefined) {
  const text = value ?? '';
  const safe = /^[=+\-@]/.test(text.trimStart()) ? `'${text}` : text;
  return `"${safe.replace(/"/g, '""')}"`;
}

function InvoiceDetails({
  currency,
  invoice,
  canExport,
  refresh,
  reload
}: {
  currency: string | undefined;
  invoice: InvoiceRecord;
  canExport: boolean;
  refresh: (invoice: InvoiceRecord) => void;
  reload: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const [paymentAmount, setPaymentAmount] = useState<string | null>(null);
  const [paymentAttempt, setPaymentAttempt] = useState<{
    key: string;
    payload: PaymentCreatePayload;
  } | null>(null);
  const [attachment, setAttachment] = useState<File>();
  const downloadRequest = useRef<AbortController | null>(null);
  useEffect(() => () => downloadRequest.current?.abort(), []);
  const [rejecting, setRejecting] = useState(false);
  const [decisionNotes, setDecisionNotes] = useState('');
  const fileInput = useRef<HTMLInputElement>(null);
  const locked = useRef(false);
  const actions = invoice.allowed_actions ?? [];

  async function mutate(
    action: () => Promise<InvoiceRecord>,
    done?: () => void,
    describeFailure = (failure: unknown) =>
      formatApiError(failure, 'Unable to complete invoice action.')
  ) {
    if (locked.current) return;
    locked.current = true;
    setPending(true);
    setError('');
    try {
      refresh(await action());
      done?.();
    } catch (failure) {
      setError(describeFailure(failure));
    } finally {
      locked.current = false;
      setPending(false);
    }
  }

  function decide(status: 'approved' | 'rejected' | 'submitted') {
    void mutate(
      () =>
        updateInvoice(invoice.id, {
          status,
          expected_revision: invoice.revision,
          ...(status === 'rejected' && decisionNotes.trim() ? { notes: decisionNotes.trim() } : {})
        }),
      () => {
        setRejecting(false);
        setDecisionNotes('');
      }
    );
  }

  function pay(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (locked.current) return;
    const attempt = paymentAttempt ?? {
      key: crypto.randomUUID(),
      payload: {
        amount: paymentAmount ?? invoice.outstanding_amount,
        payment_date: businessDate(),
        method: 'bank_transfer'
      }
    };
    setPaymentAttempt(attempt);
    void mutate(
      () => createPayment(invoice.id, attempt.payload, attempt.key),
      () => {
        setPaymentAttempt(null);
        setPaymentAmount(null);
      },
      (failure) => {
        const code = isAxiosError<{ error_code?: string }>(failure)
          ? failure.response?.data?.error_code
          : undefined;
        if (code && paymentRejectedCodes.has(code)) {
          setPaymentAttempt(null);
          return formatApiError(failure, 'Unable to record payment.');
        }
        return 'The payment result could not be confirmed. Retry this payment to check the result.';
      }
    );
  }

  async function downloadAttachment() {
    if (locked.current) return;
    locked.current = true;
    setPending(true);
    setError('');
    try {
      const request = new AbortController();
      downloadRequest.current = request;
      const file = await getInvoiceAttachment(invoice.id, request.signal);
      if (!request.signal.aborted) downloadProtectedBlob(file.blob, file.filename);
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to open the attachment.'));
    } finally {
      locked.current = false;
      setPending(false);
    }
  }

  return (
    <div className="mt-3 space-y-3">
      <PdfRecordActions
        label="invoice record PDF" authorized={canExport}
        path={`/finance/invoices/${invoice.id}/record.pdf`}
        sourceIdentity={`${invoice.id}:${invoice.revision}:${invoice.paid_total}`}
        onDenied={reload}
      />
      <dl className="grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
        {(
          [
            ['Project', invoice.project_name],
            ['Supplier', invoice.supplier_name],
            ['Invoice date', invoice.invoice_date],
            ['Due date', invoice.due_date],
            ['Amount', labelledAmount(invoice.amount, currency)],
            ['Tax', labelledAmount(invoice.tax_amount, currency)],
            ['Total', labelledAmount(invoice.total_amount, currency)],
            ['Paid', labelledAmount(invoice.paid_total, currency)],
            ['Outstanding', labelledAmount(invoice.outstanding_amount, currency)],
            ['Invoice status', invoice.status],
            ['Payment status', invoice.payment_status]
          ] as const
        ).map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd className="font-semibold">{value || '—'}</dd>
          </div>
        ))}
      </dl>
      {invoice.notes && <p className="text-sm">Notes {invoice.notes}</p>}
      {error && (
        <div className="alert-error rounded-md p-2 text-sm" role="alert">
          <p>{error}</p>
          <button className="underline" type="button" onClick={reload}>
            Refresh invoice
          </button>
        </div>
      )}
      {editing ? (
        <InvoiceForm
          currency={currency}
          invoice={invoice}
          onCancel={() => setEditing(false)}
          onSaved={(saved) => {
            refresh(saved);
            setEditing(false);
          }}
        />
      ) : actions.length > 0 ? (
        <fieldset disabled={pending} className="space-y-3">
          <div className="flex flex-wrap gap-2">
            {actions.includes('correct') && (
              <button className={actionClass} type="button" onClick={() => setEditing(true)}>
                Correct invoice
              </button>
            )}
            {actions.includes('resubmit') && (
              <button className={submitClass} type="button" onClick={() => decide('submitted')}>
                Resubmit invoice
              </button>
            )}
            {actions.includes('approve') && (
              <button className={submitClass} type="button" onClick={() => decide('approved')}>
                Approve invoice
              </button>
            )}
            {actions.includes('reject') && (
              <button
                className={actionClass}
                type="button"
                onClick={() => setRejecting(!rejecting)}
              >
                Reject invoice
              </button>
            )}
          </div>
          {rejecting && actions.includes('reject') && (
            <div className="space-y-2">
              <label className="block text-sm">
                Rejection notes
                <textarea
                  className="form-field mt-1 w-full"
                  value={decisionNotes}
                  onChange={(event) => setDecisionNotes(event.target.value)}
                />
              </label>
              <button type="button" className={actionClass} onClick={() => decide('rejected')}>
                Confirm rejection
              </button>
            </div>
          )}
          {(paymentAttempt || actions.includes('record_payment')) && (
            <form className="flex flex-wrap items-end gap-2" onSubmit={pay}>
              <label className="block text-sm">
                Payment amount
                <input
                  required
                  className="form-field mt-1 w-full"
                  inputMode="decimal"
                  readOnly={paymentAttempt !== null}
                  value={
                    paymentAttempt?.payload.amount ?? paymentAmount ?? invoice.outstanding_amount
                  }
                  onChange={(event) => setPaymentAmount(event.target.value)}
                />
              </label>
              <button type="submit" className={submitClass}>
                {paymentAttempt && !pending ? 'Retry payment' : 'Record payment'}
              </button>
            </form>
          )}
          <div className="flex flex-wrap items-end gap-2">
            {actions.includes('correct') && (
              <>
            <label className="block text-sm">
              Invoice attachment (10 MiB)
              <input
                ref={fileInput}
                className="form-field mt-1 w-full"
                type="file"
                accept=".pdf,.jpg,.jpeg,.png"
                onChange={(event) => setAttachment(event.target.files?.[0])}
              />
            </label>
            <button
              className={actionClass}
              type="button"
              disabled={!attachment}
              onClick={() => {
                if (!attachment) return;
                if (attachment.size > 10 * 1024 * 1024) {
                  setError('Invoice attachments must be 10 MiB or smaller.');
                  return;
                }
                void mutate(
                  () => uploadInvoiceAttachment(invoice.id, attachment),
                  () => {
                    setAttachment(undefined);
                    if (fileInput.current) fileInput.current.value = '';
                  }
                );
              }}
            >
              Upload attachment
            </button>
              </>
            )}
            {invoice.attachment_key && (
              <button
                className={actionClass}
                type="button"
                onClick={() => void downloadAttachment()}
              >
                Download attachment
              </button>
            )}
          </div>
        </fieldset>
      ) : null}
      {pending && (
        <p role="status" className="text-sm">
          Processing invoice action…
        </p>
      )}
      <div className="overflow-x-auto" role="region" aria-label="Payment history" tabIndex={0}>
        <table className="w-full text-left text-sm">
          <caption className="mb-1 text-left font-semibold">Payment history</caption>
          <thead className="bg-theme-main">
            <tr>
              {['Date', 'Amount', 'Method', 'Reference', 'Document'].map((heading) => (
                <th className="p-2" scope="col" key={heading}>
                  {heading}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-theme-border">
            {invoice.payments.map((payment) => (
              <tr key={payment.id}>
                <td className="p-2">{payment.payment_date}</td>
                <td className="p-2">{labelledAmount(payment.amount, currency)}</td>
                <td className="p-2">{payment.method.replace(/_/g, ' ')}</td>
                <td className="p-2">{payment.reference_number || '—'}</td>
                <td className="p-2">
                  <PdfRecordActions
                    label="payment PDF" preview={false} authorized={canExport}
                    path={`/finance/invoices/${invoice.id}/payments/${payment.id}/record.pdf`}
                    sourceIdentity={`${invoice.id}:${invoice.revision}:${payment.id}`}
                    onDenied={reload}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {!invoice.payments.length && <p className="text-sm">No recorded payments.</p>}
      </div>
    </div>
  );
}
