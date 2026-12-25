export const CATEGORIES = [
  ["lab_report", "Lab report"], ["prescription", "Paper prescription"], ["scan", "X-ray or scan"], ["discharge", "Hospital discharge paper"],
  ["vaccination", "Vaccination card"], ["bill", "Bill or receipt"], ["other", "Other document"],
];
export const PURPOSES = [["appointment", "My appointment"], ["second_opinion", "A second opinion"], ["ongoing_care", "My ongoing care"]];
export const DAYS = [["1", "1 day"], ["7", "7 days"], ["30", "30 days"]];
export const SHARE_STATE = {
  active: { label: "Shared now", tone: "good" }, stopped: { label: "Stopped by you", tone: "plain" }, ended: { label: "Time is over", tone: "plain" },
};
export const FORMS = [
  ["tablet", "Tablet"], ["capsule", "Capsule"], ["syrup", "Syrup"], ["drops", "Drops"], ["injection", "Injection"], ["inhaler", "Inhaler"],
  ["cream", "Cream"], ["ointment", "Ointment"], ["suppository", "Suppository"], ["other", "Other form"],
];
export const MEALS = [["after", "After food"], ["before", "Before food"], ["with", "With food"], ["any", "With or without food"]];
export const PRESCRIPTION_STATUS = {
  active: { label: "Active", tone: "good" },
  superseded: { label: "Replaced: do not use", tone: "bad" },
  cancelled: { label: "Cancelled: do not use", tone: "bad" },
};
export const labelOf = (list, key) => list.find(([k]) => k === key)?.[1] || "";

/** Saves a private file. It passes only through this tab. */
export function saveFile(blob, name) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
