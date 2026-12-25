export const PAYMENT_STATUS = {
  pending: { label: "Not finished", tone: "plain" },
  paid: { label: "Paid", tone: "good" },
  failed: { label: "Failed, nothing was paid", tone: "bad" },
  cancelled: { label: "Cancelled, nothing was paid", tone: "bad" },
  review: { label: "Being checked", tone: "plain" },
  refund_pending: { label: "Refund on its way", tone: "plain" },
  refunded: { label: "Refunded", tone: "dark" },
};
// A simulation never uses the words of a real payment.
export const DEMO_STATUS = {
  pending: { label: "DEMO: not finished", tone: "plain" },
  paid: { label: "DEMO: simulated, no money paid", tone: "dark" },
  failed: { label: "DEMO: simulated failure", tone: "bad" },
  cancelled: { label: "DEMO: cancelled", tone: "bad" },
  refunded: { label: "DEMO: simulated refund", tone: "dark" },
};
export const paymentStatus = ({ status, mode }) => (mode === "demo" ? DEMO_STATUS[status] : PAYMENT_STATUS[status]) || PAYMENT_STATUS.pending;
export const REVIEW_REASON = {
  risk: "The gateway marked it as risky.",
  duplicate: "This visit was already paid.",
  mismatch: "The amount or currency does not match.",
};
