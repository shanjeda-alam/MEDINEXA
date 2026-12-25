import LegalPage, { ContactEmail, Section } from "@/components/LegalPage";

export const metadata = { title: "Terms of Use — Medinexa AI" };

const english = (
  <>
    <Section title="Information, not medical care">
      <p>Medinexa AI gives general health information. It does not diagnose, prescribe or replace a doctor. Using it does not create a doctor and patient relationship.</p>
    </Section>
    <Section title="AI can be wrong">
      <p>Chat replies and photo observations are made by AI and may be incomplete or incorrect. Do not start, stop or change a medicine because of them. Ask a registered doctor.</p>
    </Section>
    <Section title="Doctor and hospital listings">
      <p>Listings on the Doctor Search page come from public sources and have not been verified by us. They are separate from the verified doctors who take appointments. A listing is not a recommendation. Please confirm details directly with the hospital before you travel.</p>
    </Section>
    <Section title="Appointments">
      <p>An appointment is a request until the doctor accepts it. We check a doctor’s BMDC registration, but the doctor is responsible for the care given. Fees are agreed with the doctor or clinic: this site takes no payment. Please cancel in time if you cannot come. Never use booking for an emergency: call 999.</p>
    </Section>
    <Section title="Medical records, lab reports and prescriptions">
      <p>Keep your own copy of every important document. Upload only documents that are yours, or that you may handle for someone in your care.</p>
      <p>A lab report explanation is made by AI. It is general information, not a diagnosis, and it can be wrong. It does not know your age, symptoms or medicines. It cannot recognize every urgent result. If your lab or doctor calls a result urgent, or you feel very ill, get medical help at once.</p>
      <p>Only verified doctors can write prescriptions here, and the doctor is responsible for them. Always check the status in your account: a downloaded copy may have been corrected or cancelled later. A pharmacy may refuse an electronic prescription.</p>
    </Section>
    <Section title="Emergencies, ambulances and payments">
      <p>This website is not an emergency service. Call 999. The first aid steps are general information. We list ambulance services that a person checked on the date shown, but we do not run them and cannot promise that one is free, comes in time or charges a fair price.</p>
      <p>You may pay a doctor’s fee online after the visit is confirmed, or pay at the clinic. A payment counts only after the payment company confirms it to us. If a paid visit is cancelled, an admin sends the whole amount back. Your bank decides how long that takes. Anything marked DEMO or TEST is not a payment.</p>
    </Section>
    <Section title="Blood donors">
      <p>While the donor service is closed, the Blood Bank page is a demo: its records are samples, not real people, and no one is notified.</p>
      <p>When it is open, donors are volunteers. We do not check their blood group, health or identity, and we do not promise that blood will be found or that a donor will come. We are not a blood bank. The hospital must test the blood and decide who can donate. In an emergency, call 999 or go to a hospital blood bank.</p>
      <ul>
        <li>Never ask for, offer or pay money for blood.</li>
        <li>Make a request only for a real need, for yourself or for someone who asked you.</li>
        <li>Use a phone number only for that request, and do not pass it on.</li>
        <li>Report anyone who breaks these rules. We may stop donors, remove requests and suspend accounts.</li>
      </ul>
    </Section>
    <Section title="Using the service fairly">
      <ul>
        <li>Give correct account details and keep your password private.</li>
        <li>Do not upload illegal or intimate images, or images of others without permission.</li>
        <li>Do not attack, overload or copy the service.</li>
      </ul>
      <p>We may limit or close accounts that break these rules.</p>
    </Section>
    <Section title="Availability">
      <p>The service may be unavailable at times, and features may change.</p>
    </Section>
    <Section title="Contact">
      <p>Questions about these terms: <ContactEmail /></p>
    </Section>
  </>
);

const bangla = (
  <>
    <Section title="তথ্য দেয়, চিকিৎসা নয়">
      <p>Medinexa AI সাধারণ স্বাস্থ্য তথ্য দেয়। এটি রোগ নির্ণয় করে না, ওষুধ লিখে দেয় না এবং ডাক্তারের বিকল্প নয়। এটি ব্যবহার করলে ডাক্তার ও রোগীর সম্পর্ক তৈরি হয় না।</p>
    </Section>
    <Section title="এআই ভুল করতে পারে">
      <p>চ্যাটের উত্তর ও ছবির পর্যবেক্ষণ এআই তৈরি করে, তাই অসম্পূর্ণ বা ভুল হতে পারে। এর ভিত্তিতে কোনো ওষুধ শুরু, বন্ধ বা পরিবর্তন করবেন না। নিবন্ধিত ডাক্তারের পরামর্শ নিন।</p>
    </Section>
    <Section title="ডাক্তার ও হাসপাতালের তালিকা">
      <p>ডাক্তার খোঁজার পাতার তালিকার তথ্য উন্মুক্ত উৎস থেকে নেওয়া এবং আমরা যাচাই করিনি। অ্যাপয়েন্টমেন্ট নেওয়া যাচাইকৃত ডাক্তারদের তালিকা আলাদা। তালিকায় থাকা মানে সুপারিশ নয়। যাওয়ার আগে সরাসরি হাসপাতালে যোগাযোগ করে নিশ্চিত হোন।</p>
    </Section>
    <Section title="অ্যাপয়েন্টমেন্ট">
      <p>ডাক্তার গ্রহণ না করা পর্যন্ত অ্যাপয়েন্টমেন্ট শুধু একটি অনুরোধ। আমরা ডাক্তারের বিএমডিসি নিবন্ধন যাচাই করি, তবে চিকিৎসার দায়িত্ব ডাক্তারের। ফি ডাক্তার বা ক্লিনিকের সাথে ঠিক করবেন: এই সাইট কোনো টাকা নেয় না। আসতে না পারলে সময়মতো বাতিল করুন। জরুরি অবস্থায় বুকিং ব্যবহার করবেন না: ৯৯৯ নম্বরে কল করুন।</p>
    </Section>
    <Section title="চিকিৎসার কাগজপত্র, ল্যাব রিপোর্ট ও প্রেসক্রিপশন">
      <p>প্রতিটি গুরুত্বপূর্ণ কাগজের নিজের কপি রাখুন। শুধু নিজের কাগজ, বা যাঁর দেখাশোনা করেন তাঁর কাগজ আপলোড করুন।</p>
      <p>ল্যাব রিপোর্টের ব্যাখ্যা এআই তৈরি করে। এটি সাধারণ তথ্য, রোগ নির্ণয় নয়, এবং ভুল হতে পারে। এটি আপনার বয়স, উপসর্গ বা ওষুধ জানে না। সব জরুরি ফলাফল এটি ধরতে পারে না। ল্যাব বা ডাক্তার কোনো ফলাফল জরুরি বললে, বা খুব অসুস্থ লাগলে, সাথে সাথে চিকিৎসা নিন।</p>
      <p>এখানে শুধু যাচাইকৃত ডাক্তার প্রেসক্রিপশন লিখতে পারেন এবং এর দায়িত্ব ডাক্তারের। সব সময় আপনার অ্যাকাউন্টে অবস্থা দেখে নিন: ডাউনলোড করা কপি পরে সংশোধন বা বাতিল হয়ে থাকতে পারে। কোনো ফার্মেসি ইলেকট্রনিক প্রেসক্রিপশন না-ও নিতে পারে।</p>
    </Section>
    <Section title="জরুরি অবস্থা, অ্যাম্বুলেন্স ও পেমেন্ট">
      <p>এই ওয়েবসাইট জরুরি সেবা নয়। ৯৯৯ নম্বরে কল করুন। প্রাথমিক চিকিৎসার ধাপগুলো সাধারণ তথ্য। দেখানো তারিখে একজন মানুষের যাচাই করা অ্যাম্বুলেন্স সেবা আমরা তালিকায় রাখি, কিন্তু আমরা সেগুলো চালাই না। অ্যাম্বুলেন্স খালি আছে, সময়মতো আসবে বা ন্যায্য ভাড়া নেবে, এমন নিশ্চয়তা দিতে পারি না।</p>
      <p>অ্যাপয়েন্টমেন্ট নিশ্চিত হওয়ার পর ডাক্তারের ফি অনলাইনে বা ক্লিনিকে দিতে পারবেন। পেমেন্ট কোম্পানি আমাদের নিশ্চিত করলেই কেবল পেমেন্ট গণ্য হয়। টাকা দেওয়া অ্যাপয়েন্টমেন্ট বাতিল হলে একজন অ্যাডমিন পুরো টাকা ফেরত পাঠান। কত সময় লাগবে তা ব্যাংকের উপর নির্ভর করে। ডেমো বা টেস্ট লেখা কিছুই আসল পেমেন্ট নয়।</p>
    </Section>
    <Section title="রক্তদাতা">
      <p>রক্তদাতা সেবা বন্ধ থাকার সময় ব্লাড ব্যাংক পাতাটি একটি ডেমো: এর রেকর্ডগুলো নমুনা, প্রকৃত মানুষ নয়, এবং কাউকে জানানো হয় না।</p>
      <p>সেবা চালু থাকলে রক্তদাতারা স্বেচ্ছাসেবী। আমরা তাঁদের রক্তের গ্রুপ, স্বাস্থ্য বা পরিচয় যাচাই করি না। রক্ত পাওয়া যাবে বা রক্তদাতা আসবেন এমন নিশ্চয়তা দিই না। আমরা ব্লাড ব্যাংক নই। হাসপাতাল রক্ত পরীক্ষা করবে এবং কে রক্ত দিতে পারবেন তা ঠিক করবে। জরুরি অবস্থায় ৯৯৯ নম্বরে কল করুন অথবা হাসপাতালের ব্লাড ব্যাংকে যান।</p>
      <ul>
        <li>রক্তের জন্য কখনও টাকা চাইবেন না, দেওয়ার প্রস্তাব করবেন না বা দেবেন না।</li>
        <li>শুধু সত্যিকারের প্রয়োজনে, নিজের জন্য বা আপনাকে বলেছেন এমন কারও জন্য অনুরোধ করুন।</li>
        <li>ফোন নম্বর শুধু ওই অনুরোধের জন্য ব্যবহার করুন এবং অন্য কাউকে দেবেন না।</li>
        <li>কেউ নিয়ম ভাঙলে অভিযোগ করুন। আমরা রক্তদাতাকে বন্ধ করতে, অনুরোধ সরাতে ও অ্যাকাউন্ট স্থগিত করতে পারি।</li>
      </ul>
    </Section>
    <Section title="ন্যায্য ব্যবহার">
      <ul>
        <li>অ্যাকাউন্টে সঠিক তথ্য দিন এবং পাসওয়ার্ড গোপন রাখুন।</li>
        <li>বেআইনি বা অন্তরঙ্গ ছবি, কিংবা অনুমতি ছাড়া অন্যের ছবি আপলোড করবেন না।</li>
        <li>সেবাটিতে আক্রমণ, অতিরিক্ত চাপ দেওয়া বা কপি করা যাবে না।</li>
      </ul>
      <p>এসব নিয়ম ভাঙলে আমরা অ্যাকাউন্ট সীমিত বা বন্ধ করতে পারি।</p>
    </Section>
    <Section title="সেবার প্রাপ্যতা">
      <p>সেবাটি কখনও কখনও বন্ধ থাকতে পারে এবং ফিচার পরিবর্তন হতে পারে।</p>
    </Section>
    <Section title="যোগাযোগ">
      <p>এই শর্তাবলি নিয়ে প্রশ্ন থাকলে: <ContactEmail /></p>
    </Section>
  </>
);

export default function TermsPage() {
  return (
    <LegalPage
      title="Terms of Use"
      updated="25 December 2026"
      updatedBn="২৫ ডিসেম্বর ২০২৬"
      english={english}
      bangla={bangla}
    />
  );
}
