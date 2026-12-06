/** "<n> min" under an hour, otherwise "<h> h <m> min". Only ever called with a real, stored minutes value. */
export function formatMinutes(minutes: number): string {
  if (minutes < 60) return `${minutes} min`;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return m === 0 ? `${h} h` : `${h} h ${m} min`;
}

export const PROVIDER_LABEL: Record<string, string> = {
  youtube: "YouTube",
  tavily: "Web",
};

export const ONET_ATTRIBUTION =
  "Includes information from O*NET (onetcenter.org) by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 license.";
