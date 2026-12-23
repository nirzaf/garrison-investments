import type { ProjectDetail } from '../../api/projects';
import { Button } from '../../components/shared/Button';
import { EmptyState } from '../../components/shared/EmptyState';
import { HelpTooltip } from '../../components/help/HelpTooltip';
import { ProjectBoqItemForm } from './ProjectBoqItemForm';
import { projectActionClass } from './ProjectFields';
import { projectHelp } from '../../guidance/content/projects';

export function ProjectBoq({
  project,
  canViewFinancial,
  canAddBoqItem,
  addingBoqItem,
  setAddingBoqItem
}: {
  project: ProjectDetail;
  canViewFinancial: boolean;
  canAddBoqItem: boolean;
  addingBoqItem: boolean;
  setAddingBoqItem: (adding: boolean) => void;
}) {
  const milestoneNames = new Map(project.milestones.map((item) => [item.id, item.name]));
  const hasItems = project.boq_items.length > 0;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1">
          <h4 className="font-semibold">Bill of quantities</h4>
          {!hasItems && <HelpTooltip topic={projectHelp.boq} />}
        </div>
        {hasItems && canAddBoqItem && !addingBoqItem && (
          <button
            data-help-avoid=""
            className={projectActionClass}
            type="button"
            onClick={() => setAddingBoqItem(true)}
          >
            Add BOQ Item
          </button>
        )}
      </div>
      {addingBoqItem && canAddBoqItem && (
        <ProjectBoqItemForm
          project={project}
          onCancel={() => setAddingBoqItem(false)}
          onCreated={() => setAddingBoqItem(false)}
        />
      )}
      {hasItems ? <div className="overflow-x-auto">
        <table className="min-w-full text-left text-sm" aria-label="Bill of quantities">
          <caption className="mb-2 text-left font-semibold">
            <div className="flex flex-wrap items-center gap-1">Bill of quantities <HelpTooltip topic={projectHelp.boq} /></div>
          </caption>
          <thead className="bg-theme-main">
            <tr>
              {[
                'Code',
                'Description',
                'Milestone',
                'Quantity',
                ...(canViewFinancial ? ['Rate', 'Planned amount'] : [])
              ].map((label) => (
                <th key={label} scope="col" className="p-2">
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-theme-border">
            {project.boq_items.map((item) => (
              <tr key={item.id}>
                <td className="p-2">{item.item_code}</td>
                <td className="p-2">{item.description}</td>
                <td className="p-2">{milestoneNames.get(item.milestone_id ?? '') ?? '—'}</td>
                <td className="p-2">
                  {item.planned_quantity} {item.unit}
                </td>
                {canViewFinancial && (
                  <>
                    <td className="p-2">{item.unit_rate ?? '—'}</td>
                    <td className="p-2">{item.planned_amount ?? '—'}</td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div> : <EmptyState title="No BOQ items added yet." description={canAddBoqItem
        ? 'Add the first planned item with its unit and quantity.' : 'Planned items will appear here once they are recorded.'}
        action={canAddBoqItem && !addingBoqItem && (
          <Button data-help-avoid="" variant="primary" onClick={() => setAddingBoqItem(true)}>Add BOQ Item</Button>
        )} />}
    </div>
  );
}
