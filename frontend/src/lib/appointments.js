export const VISIT_STATUS = {
  requested: { label: "Waiting for the doctor", tone: "plain" },
  confirmed: { label: "Confirmed", tone: "good" },
  declined: { label: "Declined", tone: "bad" },
  cancelled: { label: "Cancelled", tone: "bad" },
  completed: { label: "Completed", tone: "dark" },
  expired: { label: "Not answered in time", tone: "bad" },
};
export const CLOSED_BY = { patient: "Cancelled by the patient", doctor: "Cancelled by the doctor", admin: "Cancelled by Medinexa" };

/** The calendar day in Bangladesh, whatever the zone of this device. */
export const dhakaDay = (value) => new Date(value).toLocaleDateString("en-CA", { timeZone: "Asia/Dhaka" });
