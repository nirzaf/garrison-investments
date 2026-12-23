import { defineGuide } from '../types';

export const projectHelp = {
  boq: {
    label: 'Bill of quantities',
    text: 'The bill of quantities lists planned work and materials, with a unit and quantity for each item.'
  },
  milestone: {
    label: 'Linked milestone',
    text: 'Link the item to a project stage if it belongs to one.'
  },
  projectAccess: {
    label: 'Project access',
    text: 'Project membership controls access to its records and files.'
  },
  dependsOn: {
    label: 'Task dependency',
    text: 'Choose the task that must finish before this one starts. Leave it empty if the task stands alone.'
  },
  hrAssignment: {
    label: 'HR assignment requests',
    text: 'HR asks to add or remove someone. Approving here changes their project access.'
  }
} as const;

export const projectGuides = {
  projects: defineGuide({
    label: 'Projects',
    purpose: 'The register lists every project you can open.',
    steps: {
      browse: 'Search by name or code. Select a project to open it.',
      create: {
        text: 'Choose New project and enter the project details and dates.',
        needs: 'a project name, target end date and scope of work',
        result: 'The project opens in the register, ready for a team.',
        avoid: 'creating it twice after a lost connection. Check the register first.'
      },
      awaitAssignment: {
        text: 'Track projects awaiting assignment in the register.',
        result: 'You can open a project once a director assigns you.'
      }
    },
    offline: ['browse']
  }),
  projectCreate: defineGuide({
    label: 'New project',
    purpose: 'Set up a project with its dates, milestones and planned quantities.',
    steps: {
      details: {
        text: 'Enter the project details, then add milestones if the work has stages.',
        avoid: 'a target end date before the start date'
      },
      boq: 'Add BOQ items with a code, description, unit and quantity, or add them later.',
      draft: 'Unfinished entries are kept as a draft on this device until you create or discard it.',
      save: {
        text: 'Choose Create project when the required fields are complete.',
        result: 'The project appears in the register.'
      }
    },
    offline: ['draft']
  }),
  projectDetails: defineGuide({
    label: 'Project details',
    purpose: 'See the status, schedule, quantities and team for one project.',
    steps: {
      overview: 'Check the current status in Overview and scheduled work in Timeline.',
      edit: {
        text: 'Use Edit project to update the status or other available fields.',
        avoid: 'overwriting newer changes. Compare saved details if the project was updated.'
      },
      boq: 'Open BOQ to see planned quantities by item and milestone.',
      addBoq: 'Choose Add BOQ Item and enter a code, description, unit and quantity.',
      team: 'Use Team to see the project’s current assignments.',
      assignTeam: {
        text: 'Use Assign team member to add an eligible user.',
        result: 'They can open this project’s records straight away.'
      },
      revokeTeam: {
        text: 'Choose Remove to review the access change.',
        result: 'They lose access to this project’s records and files.'
      },
      tasks: {
        text: 'Use Timeline to manage the project’s tasks.',
        needs: 'a task name, with dates if it should appear on the chart'
      },
      finalized: 'This project is finalized. You can review its saved records.'
    },
    offline: ['overview', 'boq', 'team', 'finalized']
  })
};

export const projectSources = {
  projects: 'services/project_service.py:create_project; api/v1/projects.py:list_projects',
  projectCreate: 'ProjectCreateForm.tsx; services/project_service.py:create_project',
  projectDetails: 'services/project_service.py:allowed_actions, can_manage_manual_membership',
  boq: 'schemas/projects.py:BoqItemResponse',
  milestone: 'schemas/projects.py:BoqItemResponse.milestone_id',
  projectAccess: 'services/project_service.py:revoke_member',
  dependsOn: 'ProjectTimeline.tsx:Depends on',
  hrAssignment: 'ProjectHrAssignments.tsx; docs/HR_WORKFORCE.md:Project assignments'
};
