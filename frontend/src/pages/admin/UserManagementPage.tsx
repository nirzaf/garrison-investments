import { Button } from '../../components/shared/Button';
import { Dialog } from '../../components/shared/Dialog';
import { Pagination } from '../../components/shared/Pagination';
import { FormEvent, useCallback, useEffect, useMemo, useState } from 'react';

import {
  adminResetPassword,
  createUser,
  deactivateUser,
  listUsers,
  listUserRoles,
  updateUserRole,
  type CreateUserPayload,
  type UserRecord,
  type UserRoleOption
} from '../../api/users';
import { formatApiError } from '../../api/errors';
import { useAuth } from '../../context/useAuth';
import { useDebouncedSearch } from '../../useDebouncedSearch';
import { PageGuide } from '../../components/help/PageGuide';
import { accountGuides, accountHelp } from '../../guidance/content/account';
import { HelpTooltip } from '../../components/help/HelpTooltip';

const initialForm: CreateUserPayload = {
  email: '',
  full_name: '',
  role: '',
  employee_code: '',
  phone: '',
  designation: '',
  temporary_password: ''
};

function roleLabel(role: string) {
  return role
    .split('_')
    .map((part) => part[0].toUpperCase() + part.slice(1))
    .join(' ');
}

const USER_PAGE_SIZE = 50;

export function UserManagementPage() {
  const { user: currentUser } = useAuth();
  const canManage = currentUser?.permissions?.includes('users:manage') ?? false;
  const [roleOptions, setRoleOptions] = useState<UserRoleOption[]>([]);
  const [users, setUsers] = useState<UserRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [activeFilter, setActiveFilter] = useState('active');
  const [roleFilter, setRoleFilter] = useState('');
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebouncedSearch(search);
  const [form, setForm] = useState<CreateUserPayload>(initialForm);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isCreating, setIsCreating] = useState(false);
  const [deactivateTarget, setDeactivateTarget] = useState<UserRecord | null>(null);
  const [deactivationError, setDeactivationError] = useState<string | null>(null);
  const [deactivatingUserId, setDeactivatingUserId] = useState<string | null>(null);
  const [roleEdit, setRoleEdit] = useState<{ userId: string; role: string } | null>(null);
  const [isSavingRole, setIsSavingRole] = useState(false);
  const [roleNotice, setRoleNotice] = useState<string | null>(null);
  const [resetTarget, setResetTarget] = useState<UserRecord | null>(null);
  const [resetPassword, setResetPassword] = useState('');
  const [resetError, setResetError] = useState<string | null>(null);
  const [isResetting, setIsResetting] = useState(false);

  const filters = useMemo(
    () => ({
      active: activeFilter === 'all' ? undefined : activeFilter === 'active',
      role: roleFilter || undefined,
      search: debouncedSearch || undefined
    }),
    [activeFilter, roleFilter, debouncedSearch]
  );
  // A new filter starts again from the first page.
  const filterKey = JSON.stringify(filters);
  const [page, setPage] = useState({ filterKey, offset: 0 });
  const offset = page.filterKey === filterKey ? page.offset : 0;

  const loadUsers = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await listUsers({ ...filters, limit: USER_PAGE_SIZE, offset });
      setUsers(response.items);
      setTotal(response.total);
    } catch {
      setError('Unable to load users.');
    } finally {
      setIsLoading(false);
    }
  }, [filters, offset]);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  useEffect(() => {
    let current = true;
    void listUserRoles()
      .then((options) => {
        if (current) setRoleOptions(options);
      })
      .catch(() => {
        if (current) setError('Unable to load supported roles.');
      });
    return () => {
      current = false;
    };
  }, []);

  const assignableRoles = roleOptions.filter((option) => option.assignable);
  const roleByKey = new Map(roleOptions.map((option) => [option.role, option]));

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isCreating || !form.role) return;
    setError(null);
    setIsCreating(true);
    try {
      await createUser(form);
      setForm(initialForm);
      await loadUsers();
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to create user.'));
    } finally {
      setIsCreating(false);
    }
  }

  async function handleDeactivate(user: UserRecord) {
    if (deactivatingUserId) return;
    setDeactivationError(null);
    setDeactivatingUserId(user.id);
    try {
      await deactivateUser(user.id, user.updated_at);
      setDeactivateTarget(null);
      await loadUsers();
    } catch (failure) {
      setDeactivationError(formatApiError(failure, 'Unable to deactivate user.'));
    } finally {
      setDeactivatingUserId(null);
    }
  }

  async function handleRoleChange(event: FormEvent<HTMLFormElement>, user: UserRecord) {
    event.preventDefault();
    if (!roleEdit || roleEdit.userId !== user.id || roleEdit.role === user.role || isSavingRole) {
      return;
    }
    setError(null);
    setIsSavingRole(true);
    try {
      const updated = await updateUserRole(user.id, roleEdit.role, user.updated_at);
      setRoleEdit(null);
      setRoleNotice(`Role updated for ${updated.full_name}.`);
      await loadUsers();
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to change the user role.'));
    } finally {
      setIsSavingRole(false);
    }
  }

  function openResetPassword(user: UserRecord) {
    setResetTarget(user);
    setResetPassword('');
    setResetError(null);
  }

  async function handleResetPassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!resetTarget) return;
    setResetError(null);
    setIsResetting(true);
    try {
      await adminResetPassword(resetTarget.id, resetPassword, resetTarget.updated_at);
      setResetTarget(null);
      setResetPassword('');
    } catch (failure) {
      setResetError(
        formatApiError(failure, 'Unable to reset password. Ensure it meets the password policy.')
      );
    } finally {
      setIsResetting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-brand-600">Admin</p>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <h1 className="text-2xl font-semibold text-theme-text-primary">Users</h1>
            <PageGuide guide={accountGuides.users} steps={['find', canManage && 'create', canManage && 'role', canManage && 'reset', canManage && 'deactivate']} />
          </div>
        </div>
        <div className="grid gap-3 sm:grid-cols-3">
          <label className="block min-w-0 text-sm font-medium">
            Search users
            <input
              className="form-field mt-1"
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search"
              value={search}
            />
          </label>
          <label className="block min-w-0 text-sm font-medium">
            Filter by role
            <select
              className="form-field mt-1"
              onChange={(event) => setRoleFilter(event.target.value)}
              value={roleFilter}
            >
              <option value="">All roles</option>
              {roleOptions.map((role) => (
                <option key={role.role} value={role.role}>
                  {role.label}
                </option>
              ))}
            </select>
          </label>
          <label className="block min-w-0 text-sm font-medium">
            Account status
            <select
              className="form-field mt-1"
              onChange={(event) => setActiveFilter(event.target.value)}
              value={activeFilter}
            >
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
              <option value="all">All statuses</option>
            </select>
          </label>
        </div>
      </div>

      {error ? <p role="alert" className="alert-error rounded-md px-3 py-2 text-sm">{error}</p> : null}
      {roleNotice ? (
        <p role="status" className="text-sm text-theme-text-secondary">
          {roleNotice}
        </p>
      ) : null}

      {canManage ? (
        <section className="rounded-lg border border-theme-border bg-theme-card p-4 shadow-xs">
          <h2 className="mb-3 font-semibold">Create user</h2>
          <form aria-label="Create user" className="grid items-start gap-3 sm:grid-cols-2 lg:grid-cols-4" onSubmit={handleCreate}>
            <fieldset className="contents" disabled={isCreating}>
              <label className="block min-w-0 text-sm font-medium">
                Full name
                <input
                  className="form-field mt-1"
                  onChange={(event) => setForm({ ...form, full_name: event.target.value })}
                  placeholder="Full name"
                  required
                  value={form.full_name}
                />
              </label>
              <label className="block min-w-0 text-sm font-medium">
                Email
                <input
                  className="form-field mt-1"
                  onChange={(event) => setForm({ ...form, email: event.target.value })}
                  placeholder="Email"
                  required
                  type="email"
                  value={form.email}
                />
              </label>
              <div className="grid grid-cols-[minmax(0,1fr)_auto] items-end gap-1">
                <label className="block min-w-0 text-sm font-medium">
                Role for new user
                <select
                  className="form-field mt-1"
                  onChange={(event) => setForm({ ...form, role: event.target.value })}
                  required
                  value={form.role}
                >
                  <option value="" disabled>
                    Select a role
                  </option>
                  {assignableRoles.map((role) => (
                    <option key={role.role} value={role.role}>
                      {role.label}
                    </option>
                  ))}
                </select>
              </label>
                <HelpTooltip topic={accountHelp.businessRole} />
              </div>
              <label className="block min-w-0 text-sm font-medium">
                Employee code
                <input
                  className="form-field mt-1"
                  onChange={(event) => setForm({ ...form, employee_code: event.target.value })}
                  placeholder="Employee code"
                  required
                  value={form.employee_code}
                />
              </label>
              <label className="block min-w-0 text-sm font-medium">
                Phone
                <input
                  className="form-field mt-1"
                  onChange={(event) => setForm({ ...form, phone: event.target.value })}
                  placeholder="Phone"
                  type="tel"
                  required
                  value={form.phone}
                />
              </label>
              <label className="block min-w-0 text-sm font-medium">
                Designation (optional)
                <input
                  className="form-field mt-1"
                  onChange={(event) => setForm({ ...form, designation: event.target.value })}
                  placeholder="Designation"
                  value={form.designation ?? ''}
                />
              </label>
              <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-1">
                <label className="block min-w-0 text-sm font-medium">
                Temporary password
                <input
                  aria-describedby="create-password-help"
                  className="form-field mt-1"
                  onChange={(event) => setForm({ ...form, temporary_password: event.target.value })}
                  placeholder="Temporary password"
                  minLength={8}
                  maxLength={256}
                  required
                  autoComplete="new-password"
                  type="password"
                  value={form.temporary_password}
                />
                <span id="create-password-help" className="block text-xs font-normal text-theme-text-secondary">Use a unique password of at least 8 characters.</span>
              </label>
                <HelpTooltip topic={accountHelp.temporaryPassword} />
              </div>
              <button
                className="form-button sm:mt-6"
                disabled={isCreating || !form.role || roleOptions.length === 0}
                type="submit"
              >
                {isCreating ? 'Creating…' : 'Create user'}
              </button>
            </fieldset>
          </form>
        </section>
      ) : null}

      <section className="overflow-hidden rounded-lg border border-theme-border bg-theme-card shadow-xs">
        <div role="status" className="border-b border-theme-border px-4 py-3 text-sm text-theme-text-secondary">
          {isLoading ? 'Loading users' : `${total} ${total === 1 ? 'user' : 'users'}`}
        </div>
        <div className="relative overflow-x-auto" role="region" aria-label="User accounts" tabIndex={0}>
          <table className="min-w-full divide-y divide-theme-border text-sm">
            <thead className="bg-theme-main text-left text-xs font-semibold uppercase text-theme-text-muted">
              <tr>
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Role</th>
                <th className="px-4 py-3">Employee</th>
                <th className="px-4 py-3">Phone</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-theme-border">
              {users.map((user) => (
                <tr key={user.id}>
                  <td className="px-4 py-3">
                    <p className="font-medium text-theme-text-primary">{user.full_name}</p>
                    <p className="text-xs text-theme-text-muted">{user.email}</p>
                  </td>
                  <td className="px-4 py-3">
                    {roleEdit?.userId === user.id ? (
                      <form
                        className="flex flex-wrap items-center gap-2"
                        onSubmit={(event) => void handleRoleChange(event, user)}
                      >
                        <select
                          aria-label={`New role for ${user.full_name}`}
                          className="rounded-md border border-theme-border bg-theme-card px-2 py-1"
                          disabled={isSavingRole}
                          onChange={(event) =>
                            setRoleEdit({ userId: user.id, role: event.target.value })
                          }
                          value={roleEdit.role}
                        >
                          {assignableRoles.map((role) => (
                            <option key={role.role} value={role.role}>
                              {role.label}
                            </option>
                          ))}
                        </select>
                        <button
                          className="min-h-11 md:min-h-10 font-medium text-brand-600 hover:text-brand-700 disabled:opacity-50"
                          disabled={isSavingRole || roleEdit.role === user.role}
                          type="submit"
                        >
                          {isSavingRole ? 'Saving…' : 'Save role'}
                        </button>
                        <button
                          className="min-h-11 md:min-h-10 text-theme-text-secondary hover:opacity-80 disabled:opacity-50"
                          disabled={isSavingRole}
                          onClick={() => setRoleEdit(null)}
                          type="button"
                        >
                          Cancel
                        </button>
                      </form>
                    ) : (
                      <>
                        <span>{roleLabel(user.role)}</span>
                        {canManage &&
                        roleByKey.get(user.role)?.assignable &&
                        user.id !== currentUser?.id &&
                        user.is_active ? (
                          <button
                            className="min-h-11 md:min-h-10 ml-2 font-medium text-brand-600 hover:text-brand-700 disabled:opacity-50"
                            disabled={roleEdit !== null}
                            onClick={() => {
                              setRoleNotice(null);
                              setRoleEdit({ userId: user.id, role: user.role });
                            }}
                            type="button"
                          >
                            Change role
                          </button>
                        ) : null}
                      </>
                    )}
                  </td>
                  <td className="px-4 py-3">{user.employee_code}</td>
                  <td className="px-4 py-3">{user.phone}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-1 text-xs font-semibold ${
                        user.is_active
                          ? 'bg-[var(--status-success-bg)] text-[var(--status-success-text)]'
                          : 'bg-theme-card-elevated text-theme-text-secondary'
                      }`}
                    >
                      {user.is_active ? 'Active' : 'Inactive'}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    {canManage &&
                    roleByKey.get(user.role)?.assignable &&
                    user.is_active &&
                    user.id !== currentUser?.id ? (
                      <div className="flex items-center justify-end gap-3">
                        <button
                          className="min-h-11 md:min-h-10 text-sm font-medium text-brand-600 hover:text-brand-700"
                          onClick={() => openResetPassword(user)}
                          type="button"
                        >
                          Reset password
                        </button>
                        <button
                          className="min-h-11 md:min-h-10 text-sm font-medium text-[var(--status-error-text)] hover:opacity-80"
                          disabled={deactivatingUserId !== null}
                          onClick={() => { setDeactivationError(null); setDeactivateTarget(user); }}
                          type="button"
                        >
                          {deactivatingUserId === user.id ? 'Deactivating…' : 'Deactivate'}
                        </button>
                      </div>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {total > USER_PAGE_SIZE && (
          <Pagination label="User pages" offset={offset} limit={USER_PAGE_SIZE} total={total}
            pending={isLoading} onOffsetChange={(next) => setPage({ filterKey, offset: next })} />
        )}
      </section>

      {deactivateTarget && <Dialog open title={`Deactivate ${deactivateTarget.full_name}?`}
        busy={Boolean(deactivatingUserId)} onClose={() => setDeactivateTarget(null)}>
        {deactivationError && <p className="alert-error mb-4 rounded-lg p-3" role="alert">{deactivationError}</p>}
        <div className="flex flex-wrap justify-end gap-2">
          <Button autoFocus disabled={Boolean(deactivatingUserId)} onClick={() => setDeactivateTarget(null)}>Cancel</Button>
          <Button variant="destructive" loading={Boolean(deactivatingUserId)}
            onClick={() => void handleDeactivate(deactivateTarget)}>Deactivate</Button>
        </div>
      </Dialog>}
      {resetTarget ? (
        <Dialog open title="Reset password" busy={isResetting} onClose={() => setResetTarget(null)}>
            <p className="mb-4 text-sm text-theme-text-secondary">
              Set a new temporary password for <strong>{resetTarget.full_name}</strong>. They will
              be required to change it on next sign-in.
            </p>
            <form onSubmit={(e) => void handleResetPassword(e)}>
              <label htmlFor="temporary-password" className="mb-1 block text-sm">New temporary password</label>
              <input
                id="temporary-password"
                autoComplete="new-password"
                autoFocus
                className="mb-3 w-full rounded-md border border-theme-border bg-theme-input px-3 py-2 text-sm text-theme-text-primary placeholder-theme-text-muted focus:outline-hidden focus:ring-2 focus:ring-brand-500"
                onChange={(e) => setResetPassword(e.target.value)}
                placeholder="New temporary password"
                required
                type="password"
                value={resetPassword}
              />
              {resetError ? (
                <p className="mb-3 rounded-md border border-[var(--status-error-border)] bg-[var(--status-error-bg)] px-3 py-2 text-sm text-[var(--status-error-text)]">
                  {resetError}
                </p>
              ) : null}
              <div className="flex justify-end gap-2">
                <button
                  className="min-h-11 md:min-h-10 rounded-md px-4 py-2 text-sm font-medium text-theme-text-secondary hover:bg-theme-card-elevated"
                  disabled={isResetting}
                  onClick={() => setResetTarget(null)}
                  type="button"
                >
                  Cancel
                </button>
                <button
                  className="min-h-11 md:min-h-10 rounded-md bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
                  disabled={isResetting}
                  type="submit"
                >
                  {isResetting ? 'Resetting…' : 'Reset password'}
                </button>
              </div>
            </form>
        </Dialog>
      ) : null}
    </div>
  );
}
