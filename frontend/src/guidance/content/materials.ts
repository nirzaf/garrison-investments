import { defineGuide } from '../types';

export const materialHelp = {
  materialStages: {
    label: 'Material request quantities',
    text: 'Requested is the quantity needed. Reserved stock is set aside, and issued stock has been released.'
  },
  stockLevels: {
    label: 'Stock levels',
    text: 'On hand is what the location holds. Available is what remains after reserved stock.'
  },
  minimumStock: {
    label: 'Minimum stock',
    text: 'The lowest quantity you want to hold. It does not change the recorded stock.'
  },
  reorderLevel: {
    label: 'Reorder level',
    text: 'The quantity at which more should be ordered. It does not place an order.'
  },
  itemType: {
    label: 'Item type',
    text: 'Consumables are counted by quantity. Assets are tracked one by one with a tag. The type cannot be edited later.'
  },
  movementType: {
    label: 'Movement type',
    text: 'The type decides whether stock comes in, goes out or moves between locations, and which fields apply.'
  }
} as const;

export const materialGuides = {
  inventory: defineGuide({
    label: 'Inventory and stores',
    purpose: 'Find stock, follow material requests and see tool locations and movements.',
    steps: {
      stock: 'Find stock by location under Inventory items.',
      track: 'Use Request lifecycle to track accessible requests.',
      draft: 'Save unfinished changes from the request editor.',
      correct: 'Open the correction editor under Submission and decision history.',
      resubmit: 'Review the requested changes and give a reason before resubmitting.',
      replaceRemainder: 'Use Replace unissued remainder to keep the existing issued quantities.',
      reserve: {
        text: 'Open Request lines and enter the quantities before choosing Reserve selected.',
        needs: 'enough available stock at the source location',
        result: 'The stock is set aside for this request.'
      },
      issue: {
        text: 'Enter the issued quantities in Request lines, then choose Issue selected.',
        result: 'The stock leaves the store and a movement is recorded.',
        avoid: 'issuing more than was handed over'
      },
      cancel: 'Use Cancel request only if you want to close that request.'
    },
    offline: ['stock', 'track']
  }),
  stockRecords: defineGuide({
    label: 'Receive and move stock',
    purpose: 'Record stock that arrives, moves between locations or leaves the store.',
    steps: {
      receive: {
        text: 'Use Quick receive for a delivery of an existing item.',
        needs: 'the item, the destination and the quantity counted on arrival'
      },
      move: {
        text: 'Use the movement form for transfers, issues, returns and other changes.',
        needs: 'the locations that match the movement type',
        result: 'The balance changes and the movement appears under Recent movements.'
      },
      setup: 'Add a storage location, item or asset tag first if it is not in the lists.'
    }
  }),
  materialRequest: defineGuide({
    label: 'Material request',
    purpose: 'Ask for materials for an active project.',
    steps: {
      chooseProject: 'Choose an eligible project before filling in the request.',
      enterDetails: {
        text: 'Enter a source location, required date, purpose, specification and quantity for each item.',
        avoid: 'a vague specification. Name the size, grade or brand that is needed.'
      },
      submit: {
        text: 'Submit when quantities and supporting information are ready.',
        result: 'The request goes for technical verification and approval before stock is released.'
      },
      resubmit: 'Check the quantities and enter a reason before resubmitting.',
      noProject: 'No eligible project is currently available in this form.'
    }
  }),
  registrations: defineGuide({
    label: 'Site inventory registrations',
    purpose: 'Record items received on site, with evidence, for independent review.',
    steps: {
      read: 'Open a registration to see its items, evidence and decisions.',
      create: {
        text: 'Choose Register received items, enter what arrived and save the draft.',
        needs: 'an assigned project and the counted quantities'
      },
      submit: {
        text: 'Upload a photograph, then choose Submit registration.',
        result: 'A reviewer checks it. You can correct it if they return it.',
        avoid: 'submitting before the photograph has uploaded'
      },
      correct: 'Choose Correct registration, fix the points raised and submit again.'
    },
    offline: ['read']
  }),
  catalogue: defineGuide({
    label: 'Inventory catalogue',
    purpose: 'Item names, codes, units and stock thresholds. It never changes stock quantities.',
    steps: {
      find: 'Search by name, or change Item status to see inactive or archived items.',
      add: {
        text: 'Choose Add item and enter its name, category, type and unit.',
        avoid: 'adding a second record for an item that already exists. Search first.'
      },
      edit: 'Use Edit to correct an item. Stock already recorded stays as it is.',
      retire: {
        text: 'Deactivate an item that is no longer used. Archive removes it from current options.',
        avoid: 'archiving an item with stock history. The portal will refuse it.'
      }
    },
    offline: ['find']
  })
};

export const materialSources = {
  inventory:
    'services/inventory_service.py:material_request_actions; schemas/inventory.py:MaterialRequestAction',
  stockRecords: 'InventoryPage.tsx:Quick receive, movement form; InventoryCreateForms.tsx',
  materialRequest:
    'MaterialRequestControls.tsx; services/inventory_service.py:material_request_actions',
  registrations: 'InventoryRegistrationPanel.tsx:allowed_actions',
  catalogue: 'InventoryCataloguePage.tsx:canManage',
  materialStages: 'schemas/inventory.py:MaterialRequestLineResponse',
  stockLevels: 'InventoryPage.tsx:On hand, Reserved, Available',
  minimumStock: 'InventoryCataloguePage.tsx; InventoryCreateForms.tsx',
  reorderLevel: 'InventoryCataloguePage.tsx; InventoryCreateForms.tsx',
  itemType: 'InventoryCataloguePage.tsx:item_type',
  movementType: 'InventoryPage.tsx:Movement type'
};
