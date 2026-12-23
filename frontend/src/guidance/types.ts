import type { OfflineScope } from '../api/offlineScope';

export type HelpIdentity = OfflineScope;
export type HelpContext = {
  owner?: HelpIdentity;
  current?: HelpIdentity;
  authorized: boolean;
  online: boolean;
};
export type HelpEntry = {
  label: string;
  text: string;
};
export type GuideStepCopy =
  | string
  | {
      text: string;
      /** What must be true or ready before this step. */
      needs?: string;
      /** What happens next. */
      result?: string;
      /** The mistake people make most often here. */
      avoid?: string;
    };
export type Guide<Step extends string = string> = {
  label: string;
  /** What the feature does, in one sentence that is safe for every reader of the view. */
  purpose: string;
  steps: Readonly<Record<Step, GuideStepCopy>>;
  /** Steps that only read visible records or do supported work on this device. */
  offline?: readonly NoInfer<Step>[];
  /** Keep an open guide open even when one of its steps stops applying. */
  keepOpen?: boolean;
};
export type GuideSteps<Step extends string> = readonly (NoInfer<Step> | false | '' | null | undefined)[];
/** The step names of one guide, for screens that map server actions to steps. */
export type GuideStepOf<G> = G extends Guide<infer Step> ? Step : never;
export type HelpTarget = 'dailyReportProject' | 'materialRequestProject';

export function defineGuide<const Step extends string>(guide: Guide<Step>): Guide<Step> {
  return guide;
}
