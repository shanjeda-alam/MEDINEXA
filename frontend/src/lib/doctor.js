// The same list is in backend/app/doctor.py. A backend test compares them.
export const SPECIALIZATIONS = [
  "General Practice", "Internal Medicine", "Cardiology", "Chest Medicine", "Dentistry", "Dermatology",
  "Diabetes and Endocrinology", "Ear, Nose and Throat", "Emergency Medicine", "Eye Care", "Gastroenterology",
  "General Surgery", "Gynecology and Obstetrics", "Hematology", "Kidney Medicine", "Liver Medicine",
  "Neurology", "Neurosurgery", "Oncology", "Orthopedics", "Pediatrics", "Physical Medicine",
  "Plastic Surgery", "Psychiatry", "Radiology", "Rheumatology", "Urology", "Anesthesiology", "Pathology",
  "Public Health",
];

export const DOCUMENTS = [
  { kind: "bmdc_certificate", label: "BMDC registration certificate" },
  { kind: "degree", label: "Medical degree certificate (MBBS or BDS)" },
  { kind: "identity", label: "National ID card or passport photo page" },
];

export const BMDC_TYPES = { medical: "Medical (MBBS)", dental: "Dental (BDS)" };

export const STATUS_LABELS = {
  draft: "Not sent yet",
  pending: "Waiting for review",
  approved: "Verified",
  rejected: "Not approved",
  revoked: "Verification ended",
};

export const FIELD_LABELS = {
  full_name: "Full name, as on the BMDC certificate",
  specialization: "Specialization",
  qualifications: "Qualifications",
  experience_years: "Years of experience",
  workplace: "Hospital or clinic",
};

// Weekday numbers match the database: 0 is Sunday. Shown from Saturday, as in Bangladesh.
export const WEEKDAYS = [
  { day: 6, label: "Saturday" },
  { day: 0, label: "Sunday" },
  { day: 1, label: "Monday" },
  { day: 2, label: "Tuesday" },
  { day: 3, label: "Wednesday" },
  { day: 4, label: "Thursday" },
  { day: 5, label: "Friday" },
];

/** The page where the person can act on a notification. */
export function notificationPage(kind, area) {
  if (kind.startsWith("doctor_")) return { doctor_applied: "/doctor-register", doctor_rejected: "/doctor-register", doctor_revoked: "/doctor-register", doctor_approved: "/doctor", doctor_bookings_blocked: "/doctor/schedule", doctor_bookings_unblocked: "/doctor/schedule" }[kind] || "/doctor/profile";
  if (["appointment_requested", "appointment_moved", "payment_for_doctor"].includes(kind)) return "/doctor/appointments";
  if (kind.startsWith("appointment_")) return area === "doctor" ? "/doctor/appointments" : "/dashboard/appointments";
  if (kind.startsWith("payment_")) return "/dashboard/payments";
  if (kind === "record_shared") return "/doctor/shared-records";
  if (kind.startsWith("prescription_")) return "/dashboard/prescriptions";
  if (/^(blood_|donor_|report_)/.test(kind)) return "/dashboard/blood-bank";
  return "";
}

export const NOTIFICATION_TEXT = {
  doctor_applied: "Your doctor application was sent. An admin will review it.",
  doctor_approved: "Your doctor account is verified. Welcome to the Doctor Dashboard.",
  doctor_rejected: "Your doctor application was not approved. Open it to read the reason and try again.",
  doctor_revoked: "Your doctor verification has ended. Open your application to read the reason.",
  doctor_changes_approved: "The changes to your verified details were approved.",
  doctor_changes_rejected: "The changes to your verified details were not approved. The reason is on your profile.",
  doctor_bookings_blocked: "An admin has stopped bookings for your account. Please contact support.",
  doctor_bookings_unblocked: "You can take bookings again. Switch on your public profile on the Schedule page.",
  appointment_requested: "You have a new appointment request.",
  appointment_moved: "A patient moved an appointment and is waiting for your answer.",
  appointment_accepted: "The doctor accepted your appointment.",
  appointment_declined: "The doctor could not accept your appointment. The reason is on the Appointments page.",
  appointment_cancelled: "An appointment was cancelled.",
  appointment_place_changed: "The address of your appointment has changed. Please check it on the Appointments page.",
  blood_asked: "Someone near you needs blood. Open the Blood Bank page to answer.",
  blood_donor_accepted: "A donor accepted your blood request. The phone number is on the Blood Bank page.",
  blood_donor_stopped: "A donor stopped sharing their number for your blood request.",
  blood_donated: "A donor says they donated for your request. Please close the request if you no longer need blood.",
  blood_request_closed: "A blood request that you accepted has ended. Phone numbers are no longer shown.",
  blood_request_expired: "Your blood request ended because its date has passed.",
  blood_request_removed: "An admin removed your blood request. The reason is on the Blood Bank page.",
  donor_confirm: "Are you still available to donate blood? Please confirm on the Blood Bank page. Until then you are not listed.",
  donor_stopped: "An admin stopped your donor profile. The reason is on the Blood Bank page.",
  donor_allowed: "Your donor profile is active again.",
  report_handled: "An admin looked at your report. Thank you for telling us.",
  record_shared: "A patient shared a medical record with you. It is on the Shared Records page.",
  appointment_reminder: "You have an appointment within about a day. Please check the time and place on the Appointments page.",
  payment_received: "Your payment was confirmed. The receipt is on the Payments page.",
  payment_demo_done: "The DEMO payment is finished. It was a simulation, and no real money was paid.",
  payment_review: "Your payment arrived, but a person has to check it first. Please do not pay again.",
  payment_refunded: "Your money was sent back. Your bank can take some days to show it.",
  payment_for_doctor: "A patient paid online for an appointment.",
  prescription_issued: "Your doctor sent you a prescription. It is on the Prescriptions page.",
  prescription_corrected: "Your doctor corrected a prescription. Use only the newest one, on the Prescriptions page.",
  prescription_cancelled: "Your doctor cancelled a prescription. Do not use it. The reason is on the Prescriptions page.",
};
