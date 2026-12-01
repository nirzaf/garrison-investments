import type { OfflineScope } from '../api/offlineDb';

export type HelpIdentity = OfflineScope;
export type HelpContext = {
  owner?: HelpIdentity;
  current?: HelpIdentity;
  authorized: boolean;
  online: boolean;
};
export type HelpEntry = {
  kind: 'tooltip';
  label: string;
  text: string;
  revision: number;
};
export type GuideEntry = {
  label: string;
  steps: Readonly<Record<string, string>>;
};
export type HelpTarget = 'dailyReportProject' | 'materialRequestProject';
