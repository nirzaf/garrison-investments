import type { ProjectDetail } from '../../api/projects';
import { ProjectBoqItemForm } from './ProjectBoqItemForm';
import { projectActionClass } from './ProjectFields';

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
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h4 className="font-semibold">Bill of quantities</h4>
        {canAddBoqItem && !addingBoqItem && (
          <button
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
      <div className="overflow-x-auto">
        <table className="min-w-full text-left text-sm">
          <caption className="mb-2 text-left font-semibold">Bill of quantities</caption>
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
        {!project.boq_items.length && <p className="p-2 text-sm">No BOQ items added yet.</p>}
      </div>
    </div>
  );
}
