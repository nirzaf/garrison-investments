import { PageGuide } from '../../components/help/PageGuide';
import { supportGuides } from '../../guidance/content/support';
import type { SupportSectionKey } from './SupportShell';

export function SupportSectionGuide({
  section,
  userSelected,
  capabilities,
  recoveryOperations
}: {
  section: SupportSectionKey;
  userSelected: boolean;
  capabilities: string[];
  recoveryOperations: boolean;
}) {
  const can = (...keys: string[]) => keys.every((key) => capabilities.includes(key));
  const overview = capabilities.some((key) => key.startsWith('overview.'));
  switch (section) {
    case 'overview':
      return <PageGuide guide={supportGuides.overview} steps={['read', 'tools']} />;
    case 'people':
      // The profile page shows its own guide, built from the actions the server allows.
      return userSelected ? null : (
        <PageGuide
          guide={supportGuides.people}
          steps={[
            can('company.directory.read') && 'find',
            can('company.directory.read', 'company.accounts.manage') && 'create',
            can('company.directory.read', 'company.accounts.manage') && 'bulk'
          ]}
        />
      );
    case 'operations':
      return (
        <PageGuide
          guide={supportGuides.operations}
          steps={[
            overview && 'analytics',
            can('jobs.read') && 'jobs',
            can('company.jobs.retry') && 'retry',
            can('company.data.inspect') && 'inspect',
            can('health.read') && 'health'
          ]}
        />
      );
    case 'support':
      return (
        <PageGuide
          guide={supportGuides.support}
          steps={[
            can('cases.manage') && 'cases',
            can('incidents.read') && 'incidents',
            can('directory.read') && 'account',
            (can('account.request') || can('simulation.start')) && 'review',
            can('logs.runtime') && 'logs',
            can('logs.audit') && 'audit',
            can('simulation.start') && 'view'
          ]}
        />
      );
    case 'feedback':
      return (
        <PageGuide
          guide={supportGuides.feedback}
          authorized={can('operator.manage')}
          steps={['read', 'triage']}
        />
      );
    case 'recovery':
      return (
        <PageGuide
          guide={supportGuides.recovery}
          steps={[
            can('backups.read') && 'posture',
            recoveryOperations && 'backup',
            recoveryOperations && 'restore',
            can('account.request') && 'account'
          ]}
        />
      );
    case 'settings':
      return (
        <PageGuide
          guide={supportGuides.settings}
          steps={[
            can('config.read') && 'check',
            can('company.settings.manage') && 'edit',
            (can('config.read') || can('company.settings.manage')) && 'locked'
          ]}
        />
      );
    case 'security':
      return (
        <PageGuide
          guide={supportGuides.security}
          steps={['check', can('operator.manage') && 'custody']}
        />
      );
  }
}

export function SupportUserGuide(props: {
  change: boolean;
  sessions: boolean;
  recovery: boolean;
  preview: boolean;
}) {
  return (
    <PageGuide
      guide={supportGuides.userProfile}
      steps={[
        'diagnose',
        props.change && 'change',
        props.sessions && 'sessions',
        props.recovery && 'recovery',
        props.preview && 'preview'
      ]}
    />
  );
}
