export const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

export const REQUEST_STATUS = {
  open: { label: "Open now", tone: "good" },
  fulfilled: { label: "Blood found", tone: "dark" },
  cancelled: { label: "Cancelled", tone: "bad" },
  expired: { label: "Date passed", tone: "bad" },
  removed: { label: "Removed by an admin", tone: "bad" },
};
/** The donor's answer, as each side reads it. */
export const ANSWER_STATUS = {
  asked: { label: "Waiting for an answer", tone: "plain" },
  accepted: { label: "Accepted", tone: "good" },
  declined: { label: "Cannot help now", tone: "bad" },
  stopped: { label: "Stopped sharing", tone: "bad" },
  donated: { label: "Says they donated", tone: "dark" },
  closed: { label: "Request ended", tone: "plain" },
};
export const RELATIONS = [["self", "Myself"], ["family", "My family member"], ["other", "Someone who asked me to help"]];
export const REPORT_KINDS = [
  ["money", "Asked for money"], ["fake", "Fake request or fake donor"], ["rude", "Rude, threatening or harassing"],
  ["wrong_number", "Wrong phone number"], ["other", "Something else"],
];
export const REPORT_STATUS = [["open", "Waiting"], ["acted", "Action taken"], ["dismissed", "No action needed"]];
