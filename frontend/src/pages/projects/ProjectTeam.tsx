import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useRef, useState, type FormEvent } from 'react';
import { formatApiError, isAccessDenied, normalizeApiError } from '../../api/errors';
import {
  assignProjectMember,
  listProjectMembers,
  revokeProjectMember,
  type ProjectDetail
} from '../../api/projects';
import { ApiErrorNotice } from '../../components/shared/ApiErrorNotice';
import { Dialog } from '../../components/shared/Dialog';
import { HelpTooltip } from '../../components/help/HelpTooltip';
import { useAuth } from '../../context/useAuth';
import { ProjectInput, projectActionClass, projectSubmitClass } from './ProjectFields';
import { ProjectHrAssignments } from './ProjectHrAssignments';
import { ProjectUserPicker } from './ProjectUserPicker';
import { projectHelp } from '../../guidance/content/projects';

export function ProjectTeam({
  project,
  canEdit,
  canReviewHrRequests,
  active
}: {
  project: ProjectDetail;
  canEdit: boolean;
  canReviewHrRequests: boolean;
  active: boolean;
}) {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const members = useQuery({
    queryKey: ['project-members', project.id, user?.id],
    queryFn: ({ signal }) => listProjectMembers(project.id, signal),
    enabled: active,
    retry: false
  });
  const [selectedUser, setSelectedUser] = useState('');
  const [role, setRole] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [confirmedRevision, setConfirmedRevision] = useState(0);
  const [removal, setRemoval] = useState<{ userId: string; name: string; revision: number }>();
  const [reviewRequired, setReviewRequired] = useState(false);
  const cancelRemoval = useRef<HTMLButtonElement>(null);
  const locked = useRef(false);
  const currentMembers = isAccessDenied(members.error) ? undefined : members.data;
  const canAssign = project.allowed_member_actions?.includes('assign') ?? false;
  const canRevoke = project.allowed_member_actions?.includes('revoke') ?? false;
  const removalMember = currentMembers?.find((member) => member.user_id === removal?.userId);
  const needsReview = reviewRequired || removal?.revision !== project.revision;
  const currentRevisionReady = project.revision >= confirmedRevision;

  async function refreshTeam() {
    await Promise.all(
      [
        ['project-members', project.id],
        ['project-detail', project.id],
        ['project-timeline', project.id],
        ['project-hr-assignment-requests', project.id],
        ['hr', 'assignment-requests'],
        ['projects'],
        ['dashboard-summary']
      ].map((queryKey) => queryClient.invalidateQueries({ queryKey }))
    );
  }

  async function assign(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (locked.current || !canAssign || !selectedUser || !currentRevisionReady) return;
    locked.current = true;
    setPending(true);
    setError('');
    try {
      await assignProjectMember(project.id, {
        user_id: selectedUser,
        role_in_project: role.trim() || null,
        expected_revision: project.revision
      });
      setSelectedUser('');
      setRole('');
      await refreshTeam();
    } catch (failure) {
      setError(formatApiError(failure, 'Unable to assign this member.'));
      void queryClient.invalidateQueries({ queryKey: ['project-detail', project.id] });
    } finally {
      locked.current = false;
      setPending(false);
    }
  }

  async function revoke() {
    if (!removal || !removalMember || !canRevoke || needsReview || locked.current) return;
    locked.current = true;
    setPending(true);
    setError('');
    setNotice('');
    try {
      const result = await revokeProjectMember(project.id, removal.userId, removal.revision);
      setConfirmedRevision(result.revision);
      setRemoval(undefined);
      setNotice('Project access removed.');
    } catch (failure) {
      setError(
        formatApiError(
          failure,
          'Could not confirm project access removal. Review the current team before retrying.'
        )
      );
      setReviewRequired(true);
    } finally {
      await refreshTeam();
      locked.current = false;
      setPending(false);
    }
  }

  async function reviewRemoval() {
    if (!removal || locked.current) return;
    locked.current = true;
    setPending(true);
    setError('');
    const detailKey = ['project-detail', project.id, user?.id];
    try {
      const [, refreshedMembers] = await Promise.all([
        queryClient.refetchQueries({ queryKey: detailKey, exact: true }, { throwOnError: true }),
        members.refetch({ throwOnError: true })
      ]);
      const current = queryClient.getQueryData<ProjectDetail>(detailKey);
      const target = refreshedMembers.data?.find((member) => member.user_id === removal.userId);
      if (!current?.allowed_member_actions?.includes('revoke') || !target) {
        setRemoval(undefined);
        return;
      }
      setRemoval({
        userId: target.user_id,
        name: target.user_name || 'this member',
        revision: current.revision
      });
      setReviewRequired(false);
    } catch (failure) {
      setError(
        formatApiError(
          failure,
          'Unable to refresh the project team. Review the removal again to retry.'
        )
      );
    } finally {
      locked.current = false;
      setPending(false);
    }
  }

  return (
    <div className="space-y-3">
      <h4 className="font-semibold">Project team</h4>
      {canReviewHrRequests && active && (
        <ProjectHrAssignments
          projectId={project.id}
          revision={project.revision}
          canApprove={canEdit}
        />
      )}
      {members.isPending && (
        <p role="status" className="text-sm">
          Loading project team…
        </p>
      )}
      {members.isFetching && members.data && (
        <p role="status" className="text-sm">
          Refreshing project team…
        </p>
      )}
      {members.isError && (
        <ApiErrorNotice
          error={normalizeApiError(members.error, 'Unable to load project team.')}
          pending={members.isFetching}
          actions={[{ label: 'Retry team', onClick: () => void members.refetch(), retry: true }]}
        />
      )}
      {notice && <p role="status">{notice}</p>}
      {currentMembers?.length ? (
        <ul className="divide-y divide-theme-border">
          {currentMembers.map((member) => (
            <li className="py-2 text-sm" key={member.id}>
              <strong>{member.user_name || 'Unavailable user'}</strong>
              {member.role_in_project && ` · ${member.role_in_project}`}
              {canRevoke && (
                <button
                  type="button"
                  className={projectActionClass}
                  aria-label={`Remove ${member.user_name || 'member'}`}
                  disabled={pending || !currentRevisionReady}
                  onClick={() => {
                    setError('');
                    setNotice('');
                    setReviewRequired(false);
                    setRemoval({
                      userId: member.user_id,
                      name: member.user_name || 'this member',
                      revision: project.revision
                    });
                  }}
                >
                  Remove
                </button>
              )}
            </li>
          ))}
        </ul>
      ) : (
        members.isSuccess && <p className="text-sm">No assigned team members.</p>
      )}
      <Dialog
        open={Boolean(removal && canRevoke && currentMembers)}
        onClose={() => setRemoval(undefined)}
        title="Remove project access"
        description={
          removal
            ? `${removal.name} will lose access to this project. Their portal account will remain in place.`
            : undefined
        }
        busy={pending}
        initialFocus={cancelRemoval}
      >
        {error && <p role="alert">{error}</p>}
        {!removalMember && <p role="status">This member is no longer listed on the team.</p>}
        {removalMember && needsReview && (
          <button
            type="button"
            className={projectActionClass}
            disabled={pending || members.isFetching || !currentRevisionReady}
            onClick={() => void reviewRemoval()}
          >
            Review removal again
          </button>
        )}
        <button
          type="button"
          data-help-avoid=""
          className={projectActionClass}
          disabled={pending || !removalMember || needsReview}
          onClick={() => void revoke()}
        >
          Remove access
        </button>
        <button
          ref={cancelRemoval}
          type="button"
          className={projectActionClass}
          disabled={pending}
          onClick={() => setRemoval(undefined)}
        >
          Cancel
        </button>
        {removalMember && <HelpTooltip topic={projectHelp.projectAccess} />}
      </Dialog>
      {canAssign && active && (
        <form
          onSubmit={(event) => void assign(event)}
          className="rounded-md border border-theme-border p-3"
        >
          <h5 className="mb-2 font-semibold">Assign team member</h5>
          {error && !removal && (
            <p role="alert" className="alert-error mb-2 rounded-md p-2 text-sm">
              {error}
            </p>
          )}
          <fieldset
            disabled={pending || !currentRevisionReady}
            className="grid gap-3 sm:grid-cols-2"
          >
            <ProjectUserPicker
              label="Team member"
              value={selectedUser}
              onChange={setSelectedUser}
              required
            />
            <ProjectInput
              label="Role in project"
              maxLength={50}
              value={role}
              onChange={(e) => setRole(e.target.value)}
            />
            <div>
              <button className={projectSubmitClass} disabled={!selectedUser} type="submit">
                {pending ? 'Assigning…' : 'Assign member'}
              </button>
            </div>
          </fieldset>
        </form>
      )}
    </div>
  );
}
