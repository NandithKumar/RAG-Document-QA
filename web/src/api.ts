export type Space = { id: string; name: string };
export type Doc = {
  id: string;
  name: string;
  bytes: number;
  version: number;
  active: number;
  count: number;
  created: string;
};
export type Passage = {
  id: number;
  doc: string;
  location: string;
  position: number;
  body: string;
  name: string;
  version: number;
  ref: string;
};
export type Row = {
  id: number;
  doc: string;
  field: string;
  value: string;
  location: string;
  quote: string;
};
export type Change = {
  kind: string;
  before: Passage[];
  after: Passage[];
  numbers_changed: boolean;
};
export type Answer = {
  status: string;
  ms: number;
  query: string;
  sources: Passage[];
  claims: { claim: string; ref: string; quote: string }[];
  note: string;
};
export const title = (d: Doc | Passage) => d.name + " · v" + d.version;
export async function api<T>(
  path: string,
  method = "GET",
  input?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const file = input instanceof File;
  const response = await fetch("/api/v1/" + path, {
    method,
    headers: {
      "X-RAG-Client": "local",
      "Content-Type": file ? "application/octet-stream" : "application/json",
    },
    body: file ? input : JSON.stringify(input),
    signal,
  });
  if (!response.ok)
    throw new Error(
      (await response.json().catch(() => null))?.detail ||
        "Request failed. Check the local server.",
    );
  if (response.headers.get("Content-Type")?.includes("text/csv"))
    return (await response.blob()) as T;
  return response.json();
}
export function download(file: string, blob: Blob) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = file;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
export const examples = [
  [
    "Travel policy.md",
    "# Meals\nThe daily meal allowance is INR 700 for approved work travel.\n\n# Claims\nSubmit receipts within 14 days of your return.\n\n# Approval\nOwner: Finance team\nEffective: 2026-01-01",
  ],
  [
    "Travel policy.md",
    "# Meals\nThe daily meal allowance is INR 950 for approved work travel.\n\n# Claims\nSubmit receipts within 30 days of your return.\n\n# Approval\nOwner: Finance team\nEffective: 2026-07-01",
  ],
  [
    "Field guide.md",
    "# Rail bookings\nReserve train tickets through the travel desk at least five working days before departure.\n\n# Overnight stays\nThe hotel budget is INR 3200 per night. Get written approval for exceptions.\n\n# Help\nOwner: Operations team",
  ],
  [
    "Office handbook.md",
    "# Equipment\nReturn loan equipment to the IT desk on the last day of the assignment.\n\n# Remote work\nTeam members may work remotely on Fridays.",
  ],
];
