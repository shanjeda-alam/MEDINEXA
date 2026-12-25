import AiProvider from "@/components/AiProvider";
import LegalPage, { ContactEmail, Section } from "@/components/LegalPage";

export const metadata = { title: "Privacy Policy — Medinexa AI" };

const english = (
  <>
    <Section title="What we collect">
      <ul>
        <li><strong>Account:</strong> your name, email, an encrypted (hashed) password and whether you confirmed your email.</li>
        <li><strong>Profile, if you add it:</strong> blood group, area and date of birth.</li>
        <li><strong>Chat:</strong> your messages and the replies, so you can see your history.</li>
        <li><strong>Demo blood requests:</strong> if you saved one while the Blood Bank page was a demo, only you can see it. It is never sent to donors.</li>
        <li><strong>Photo consent:</strong> the last time you agreed to send a photo.</li>
      </ul>
    </Section>
    <Section title="Photos">
      <p>We ask for your consent each time. Before a photo is sent, our server removes its location (GPS) and camera details. We do not save the photo. If you send it in the chat, the file name and the written result are saved in your chat history.</p>
      <p>We cannot remove things visible in the picture, such as a face, name or document. Please do not send intimate photos, or photos of another person without their permission.</p>
    </Section>
    <Section title="Location">
      <p>We use your location only when you press the location button or search for an area. It is sent to OpenStreetMap services to find hospitals. We do not save it to your account.</p>
    </Section>
    <Section title="If you register as a doctor">
      <ul>
        <li>We collect your phone number, BMDC number, qualifications, workplace and photos of your BMDC certificate, degree and ID.</li>
        <li>Only our admins can view the photos, to verify you. They are stored encrypted, and every viewing is recorded. We compare your details with the official BMDC website.</li>
        <li>The ID photo is deleted 30 days after the decision. If you are approved, we keep the two certificates while you are a verified doctor. If you are not approved, or your verification ends, all the photos are deleted after 30 days. Photos in an unfinished application are deleted after 90 days.</li>
        <li>Patients see your profile and free times only after you switch this on yourself. You can switch it off at any time. Your phone number and email are never shown.</li>
      </ul>
    </Section>
    <Section title="Appointments">
      <ul>
        <li>When you book, the doctor sees only the name, phone number (optional) and note that you write for that appointment. Doctors cannot see your chats, photos, health profile or email.</li>
        <li>If a request is declined, cancelled or not answered, the doctor can no longer see those details. After a visit you can erase them yourself with “Stop sharing”. Notes and phone numbers are erased 90 days after the appointment.</li>
        <li>Our admins can see that an appointment exists, with its doctor, time and status, but not your name, phone number or note. If there is a complaint, they can look up the account number, and this is recorded.</li>
        <li>If a doctor closes their account, your record of the visit stays in your own history.</li>
      </ul>
    </Section>
    <Section title="If you become a blood donor or ask for blood">
      <ul>
        <li><strong>Donors:</strong> you are listed only if you agree. Signed-in users who confirmed their email can then see the name you choose to show, your blood group, district, area and availability. Your full name and phone number go only to a person whose request you accept. Your date of birth is never shown.</li>
        <li><strong>People asking for blood:</strong> matching donors see the blood group, number of bags, hospital, area, date, note and whether it is for you, your family or someone else. Your contact name and phone number go only to a donor who accepts.</li>
        <li>Phone numbers stop being shown when the request ends, or when the donor stops sharing. We cannot take back a number that someone already wrote down.</li>
        <li>You can pause or leave the donor list at any time. Leaving deletes your donor details at once. If you do not confirm for 180 days that you are still available, you are hidden, and after 365 days your donor details are deleted.</li>
        <li>Contact names, phone numbers and notes are erased 30 days after a request ends. The list of donors asked is deleted after 90 days, except where someone chose never to be matched again. Handled reports are deleted after one year.</li>
        <li>Our admins can see donors’ shown names, blood groups and districts, blood requests without contact details, and reports with what you write in them. If they look up who made a request, it is recorded.</li>
      </ul>
    </Section>
    <Section title="Medical records and lab reports">
      <ul>
        <li>The documents you upload, with their titles, dates, names and notes, are stored encrypted in our private database. There is no public link to them.</li>
        <li>No page of our admin panel can open them. As with any online service, the person who runs the server holds the key and could technically reach stored data. This is allowed only to repair a fault or where the law requires it.</li>
        <li>A doctor sees a document only if you share it with that doctor, for 1, 7 or 30 days. The doctor sees your account name, the title, date, hospital and pages, but not your private note. You can stop at any time and see when it was opened. We cannot take back what was already seen.</li>
        <li>If you ask us to read a lab report, it is sent to our AI provider, <AiProvider />, after you agree. From a PDF with text we first remove lines with names, phone numbers and IDs, but we cannot promise to find every one. A photo or scan is sent with everything visible on it. For the explanation we send only the test names and whether a value is below, within or above the range on your report.</li>
        <li>We keep a document until you delete it. Deleting it also deletes its shares, values and explanations at once. Ended shares are forgotten after 90 days.</li>
      </ul>
    </Section>
    <Section title="Prescriptions">
      <ul>
        <li>A prescription holds your name, age, medicines and the doctor’s details. It is stored encrypted. You and the doctor who wrote it can read it. No page of our admin panel can.</li>
        <li>A prescription cannot be changed after it is sent. Corrected and cancelled ones stay visible and are marked, so that nobody uses them by mistake.</li>
        <li>If the doctor closes their account, you keep your prescriptions. If you delete your account, they are deleted for you and for the doctor, so download them first.</li>
      </ul>
    </Section>
    <Section title="Emergency SOS and ambulances">
      <ul>
        <li>These pages work without an account. Your location is shown on your own screen. It is sent to our server only when you search for ambulances near you, used for that search and not stored.</li>
        <li>If you press a map button, Google Maps opens and receives that place.</li>
        <li>You can save up to 3 emergency contacts. Only you can see them. Please ask those people first. A text message opens in your phone’s own app, and we send nothing.</li>
      </ul>
    </Section>
    <Section title="Payments">
      <ul>
        <li>Online payment is optional. While a page says DEMO, everything is simulated: no money moves and no payment company is contacted.</li>
        <li>For a real or test payment we send your name, email, mobile number, the amount and a reference to the payment company <strong>SSLCOMMERZ</strong>. We do not send the doctor’s name or the reason for the visit. You type card or wallet details only on its own page, and we never see them.</li>
        <li>We keep the reference, amount, status, bank transaction number and times. The doctor sees only whether the visit is paid. Our admins see payments with the appointment number, not your name.</li>
        <li>Payment records must stay for bookkeeping. If you delete your account, they are kept without any link to you.</li>
      </ul>
    </Section>
    <Section title="Who receives your data">
      <ul>
        <li><strong><AiProvider /></strong> receives most chat messages, a few recent messages from the same conversation, and the photos and lab reports you agree to send, to create AI replies.</li>
        <li><strong>Supabase</strong> stores our database.</li>
        <li><strong>OpenStreetMap services</strong> receive map and area searches.</li>
        <li><strong>Our email provider</strong> receives your email address when we send you a confirmation or password link, or tell you that an appointment or blood request has news. These emails contain no health information, blood group, name or time of the appointment.</li>
        <li><strong>Our hosting provider</strong> runs the website and may keep short technical logs.</li>
      </ul>
      <p>These companies may process data outside Bangladesh. We do not sell your data or use it for advertising.</p>
      <p><strong>Our admins</strong> can see your name, email, sign-up date and whether your account is suspended. They cannot open your chats, photos or health profile in the admin panel. What they can see about appointments and blood requests is explained above. Every time an admin opens an account, it is recorded.</p>
    </Section>
    <Section title="Your choices">
      <p>You can use the directory without the AI chat. On the My Profile page you can correct your details, download a copy of your data, or delete your account. You can delete your chat history on the chat page. If you cannot sign in, email <ContactEmail /> from the address on your account. You may also withdraw your consent at any time by not sending more photos.</p>
    </Section>
    <Section title="How long we keep it">
      <p>We keep account data until you delete your account. Backup copies are removed later, when they expire.</p>
      <p>Our security log keeps events such as a password change or account deletion with the account number only, without your name, email or health details. These entries stay after an account is deleted.</p>
    </Section>
    <Section title="Security">
      <p>Traffic is encrypted, passwords are hashed, and each patient can see only their own records. No system is perfectly safe. If a breach affects you, we will tell you.</p>
    </Section>
    <Section title="Children">
      <p>This service is for adults. A parent or guardian should use it on behalf of anyone under 18.</p>
    </Section>
    <Section title="Contact">
      <p><ContactEmail /></p>
    </Section>
  </>
);

const bangla = (
  <>
    <Section title="আমরা কী তথ্য রাখি">
      <ul>
        <li><strong>অ্যাকাউন্ট:</strong> আপনার নাম, ইমেইল, এনক্রিপ্ট (হ্যাশ) করা পাসওয়ার্ড এবং ইমেইল নিশ্চিত করেছেন কি না।</li>
        <li><strong>প্রোফাইল, যদি আপনি দেন:</strong> রক্তের গ্রুপ, এলাকা ও জন্মতারিখ।</li>
        <li><strong>চ্যাট:</strong> আপনার বার্তা ও উত্তর, যাতে আপনি আগের কথোপকথন দেখতে পারেন।</li>
        <li><strong>ডেমো রক্তের অনুরোধ:</strong> ব্লাড ব্যাংক পাতা ডেমো থাকার সময় কিছু সংরক্ষণ করে থাকলে শুধু আপনিই তা দেখতে পান। এটি কখনও রক্তদাতাদের পাঠানো হয় না।</li>
        <li><strong>ছবির সম্মতি:</strong> শেষ কবে ছবি পাঠাতে সম্মতি দিয়েছেন।</li>
      </ul>
    </Section>
    <Section title="ছবি">
      <p>প্রতিবার আমরা আপনার সম্মতি নিই। ছবি পাঠানোর আগে আমাদের সার্ভার ছবির অবস্থান (GPS) ও ক্যামেরার তথ্য মুছে ফেলে। আমরা ছবিটি সংরক্ষণ করি না। চ্যাটে ছবি পাঠালে ফাইলের নাম ও লিখিত ফলাফল আপনার চ্যাটের ইতিহাসে থাকে।</p>
      <p>ছবিতে যা দেখা যায়, যেমন মুখ, নাম বা কাগজপত্র, তা আমরা মুছতে পারি না। অন্তরঙ্গ ছবি বা অনুমতি ছাড়া অন্য কারও ছবি পাঠাবেন না।</p>
    </Section>
    <Section title="অবস্থান">
      <p>আপনি অবস্থানের বাটন চাপলে বা এলাকা খুঁজলে তবেই আমরা অবস্থান ব্যবহার করি। হাসপাতাল খুঁজতে এটি OpenStreetMap সেবায় পাঠানো হয়। আমরা এটি আপনার অ্যাকাউন্টে সংরক্ষণ করি না।</p>
    </Section>
    <Section title="ডাক্তার হিসেবে নিবন্ধন করলে">
      <ul>
        <li>আমরা আপনার ফোন নম্বর, বিএমডিসি নম্বর, যোগ্যতা, কর্মস্থল এবং বিএমডিসি সনদ, ডিগ্রি ও পরিচয়পত্রের ছবি নিই।</li>
        <li>আপনাকে যাচাই করার জন্য শুধু আমাদের অ্যাডমিনরা ছবিগুলো দেখতে পারেন। এগুলো এনক্রিপ্ট করে রাখা হয় এবং প্রতিবার দেখা রেকর্ড হয়। আমরা আপনার তথ্য বিএমডিসির সরকারি ওয়েবসাইটের সাথে মিলিয়ে দেখি।</li>
        <li>সিদ্ধান্তের ৩০ দিন পর পরিচয়পত্রের ছবি মুছে ফেলা হয়। অনুমোদিত হলে আপনি যাচাইকৃত ডাক্তার থাকা পর্যন্ত দুটি সনদ রাখা হয়। অনুমোদন না হলে বা যাচাই শেষ হলে ৩০ দিন পর সব ছবি মুছে ফেলা হয়। অসম্পূর্ণ আবেদনের ছবি ৯০ দিন পর মুছে ফেলা হয়।</li>
        <li>আপনি নিজে চালু করার পরই রোগীরা আপনার প্রোফাইল ও খালি সময় দেখতে পান। যেকোনো সময় বন্ধ করতে পারবেন। আপনার ফোন নম্বর ও ইমেইল কখনও দেখানো হয় না।</li>
      </ul>
    </Section>
    <Section title="অ্যাপয়েন্টমেন্ট">
      <ul>
        <li>বুক করার সময় আপনি ওই অ্যাপয়েন্টমেন্টের জন্য যে নাম, ফোন নম্বর (ঐচ্ছিক) ও নোট লেখেন, ডাক্তার শুধু সেটুকুই দেখেন। আপনার চ্যাট, ছবি, স্বাস্থ্য প্রোফাইল বা ইমেইল ডাক্তার দেখতে পান না।</li>
        <li>অনুরোধ ফিরিয়ে দেওয়া হলে, বাতিল হলে বা উত্তর না এলে ডাক্তার আর ওই তথ্য দেখতে পান না। অ্যাপয়েন্টমেন্টের পর আপনি নিজেই তা মুছতে পারেন। নোট ও ফোন নম্বর অ্যাপয়েন্টমেন্টের ৯০ দিন পর মুছে ফেলা হয়।</li>
        <li>আমাদের অ্যাডমিনরা অ্যাপয়েন্টমেন্টের ডাক্তার, সময় ও অবস্থা দেখতে পারেন, কিন্তু আপনার নাম, ফোন নম্বর বা নোট নয়। অভিযোগ এলে তাঁরা অ্যাকাউন্ট নম্বর খুঁজতে পারেন এবং তা রেকর্ড হয়।</li>
        <li>ডাক্তার অ্যাকাউন্ট বন্ধ করলেও আপনার অ্যাপয়েন্টমেন্টের রেকর্ড আপনার নিজের ইতিহাসে থাকে।</li>
      </ul>
    </Section>
    <Section title="রক্তদাতা হলে বা রক্ত চাইলে">
      <ul>
        <li><strong>রক্তদাতা:</strong> আপনি সম্মতি দিলেই কেবল তালিকায় আসবেন। তখন ইমেইল নিশ্চিত করা ও সাইন ইন করা ব্যবহারকারীরা আপনার বেছে নেওয়া নাম, রক্তের গ্রুপ, জেলা, এলাকা ও রক্ত দিতে পারবেন কি না তা দেখতে পান। আপনার পুরো নাম ও ফোন নম্বর শুধু সেই ব্যক্তি পান যাঁর অনুরোধ আপনি গ্রহণ করেন। আপনার জন্মতারিখ কখনও দেখানো হয় না।</li>
        <li><strong>যিনি রক্ত চান:</strong> মিলে যাওয়া রক্তদাতারা রক্তের গ্রুপ, কত ব্যাগ, হাসপাতাল, এলাকা, তারিখ, নোট এবং এটি আপনার, পরিবারের না অন্য কারও জন্য তা দেখেন। আপনার যোগাযোগের নাম ও ফোন নম্বর শুধু গ্রহণ করা রক্তদাতা পান।</li>
        <li>অনুরোধ শেষ হলে বা রক্তদাতা বন্ধ করলে ফোন নম্বর আর দেখানো হয় না। কেউ আগেই নম্বর লিখে রাখলে আমরা তা ফেরত নিতে পারি না।</li>
        <li>যেকোনো সময় বিরতি নিতে বা তালিকা ছাড়তে পারবেন। তালিকা ছাড়লে আপনার রক্তদাতার তথ্য সাথে সাথে মুছে যায়। ১৮০ দিন নিশ্চিত না করলে আপনাকে আর দেখানো হয় না, আর ৩৬৫ দিন পর রক্তদাতার তথ্য মুছে ফেলা হয়।</li>
        <li>অনুরোধ শেষ হওয়ার ৩০ দিন পর যোগাযোগের নাম, ফোন নম্বর ও নোট মুছে ফেলা হয়। কাদের অনুরোধ পাঠানো হয়েছিল সেই তালিকা ৯০ দিন পর মুছে যায়, তবে কেউ আর কখনও যুক্ত হতে না চাইলে সেটুকু থাকে। নিষ্পত্তি হওয়া অভিযোগ এক বছর পর মুছে ফেলা হয়।</li>
        <li>আমাদের অ্যাডমিনরা রক্তদাতার প্রদর্শিত নাম, রক্তের গ্রুপ ও জেলা, যোগাযোগের তথ্য ছাড়া রক্তের অনুরোধ এবং অভিযোগে আপনি যা লেখেন তা দেখতে পারেন। কে অনুরোধ করেছেন তা খুঁজলে সেটি রেকর্ড হয়।</li>
      </ul>
    </Section>
    <Section title="চিকিৎসার কাগজপত্র ও ল্যাব রিপোর্ট">
      <ul>
        <li>আপনার আপলোড করা কাগজ, এর শিরোনাম, তারিখ, নাম ও নোটসহ, আমাদের নিজস্ব ডেটাবেসে এনক্রিপ্ট করে রাখা হয়। এগুলোর কোনো উন্মুক্ত লিংক নেই।</li>
        <li>আমাদের অ্যাডমিন প্যানেলের কোনো পাতা থেকে এগুলো খোলা যায় না। যেকোনো অনলাইন সেবার মতোই, যিনি সার্ভার চালান তাঁর কাছে কী থাকে এবং কারিগরিভাবে তিনি সংরক্ষিত তথ্যে পৌঁছাতে পারেন। শুধু ত্রুটি সারাতে বা আইনের প্রয়োজনে এটি করা যাবে।</li>
        <li>আপনি কোনো ডাক্তারের সাথে ১, ৭ বা ৩০ দিনের জন্য শেয়ার করলেই কেবল তিনি কাগজটি দেখতে পান। তিনি আপনার অ্যাকাউন্টের নাম, শিরোনাম, তারিখ, হাসপাতাল ও পৃষ্ঠা দেখেন, ব্যক্তিগত নোট নয়। যেকোনো সময় বন্ধ করতে পারবেন এবং কখন খোলা হয়েছে তা দেখতে পাবেন। যা আগেই দেখা হয়েছে তা আমরা ফেরত নিতে পারি না।</li>
        <li>ল্যাব রিপোর্ট পড়তে বললে আপনার সম্মতি নিয়ে সেটি আমাদের এআই সেবাদাতা <AiProvider />-এর কাছে পাঠানো হয়। লেখাসহ পিডিএফ হলে আগে নাম, ফোন নম্বর ও আইডি থাকা লাইন বাদ দেওয়া হয়, তবে সব ধরা পড়বে এমন নিশ্চয়তা নেই। ছবি বা স্ক্যানে যা দেখা যায় সবই যায়। ব্যাখ্যার জন্য শুধু পরীক্ষার নাম এবং ফলাফল রিপোর্টের সীমার নিচে, মধ্যে না উপরে তা পাঠানো হয়।</li>
        <li>আপনি না মোছা পর্যন্ত কাগজ রাখা হয়। মুছলে এর শেয়ার, ফলাফল ও ব্যাখ্যা সাথে সাথে মুছে যায়। শেষ হওয়া শেয়ারের তথ্য ৯০ দিন পর মুছে ফেলা হয়।</li>
      </ul>
    </Section>
    <Section title="প্রেসক্রিপশন">
      <ul>
        <li>প্রেসক্রিপশনে আপনার নাম, বয়স, ওষুধ ও ডাক্তারের তথ্য থাকে। এটি এনক্রিপ্ট করে রাখা হয়। আপনি ও যে ডাক্তার লিখেছেন তিনি পড়তে পারেন। আমাদের অ্যাডমিন প্যানেলের কোনো পাতা থেকে পড়া যায় না।</li>
        <li>পাঠানোর পর প্রেসক্রিপশন বদলানো যায় না। সংশোধিত ও বাতিল প্রেসক্রিপশন চিহ্নসহ দেখা যায়, যাতে কেউ ভুল করে ব্যবহার না করেন।</li>
        <li>ডাক্তার অ্যাকাউন্ট বন্ধ করলেও আপনার প্রেসক্রিপশন থাকে। আপনি অ্যাকাউন্ট মুছলে আপনার ও ডাক্তার দুজনের কাছ থেকেই মুছে যায়, তাই আগে ডাউনলোড করুন।</li>
      </ul>
    </Section>
    <Section title="জরুরি এসওএস ও অ্যাম্বুলেন্স">
      <ul>
        <li>এই পাতাগুলো অ্যাকাউন্ট ছাড়াই কাজ করে। আপনার লোকেশন আপনার নিজের স্ক্রিনে দেখানো হয়। কাছের অ্যাম্বুলেন্স খুঁজলেই কেবল তা আমাদের সার্ভারে যায়, শুধু ওই খোঁজায় ব্যবহৃত হয় এবং সংরক্ষণ করা হয় না।</li>
        <li>মানচিত্রের বাটন চাপলে গুগল ম্যাপস খোলে এবং ওই জায়গাটি জানতে পারে।</li>
        <li>৩টি পর্যন্ত জরুরি যোগাযোগ সংরক্ষণ করতে পারবেন। শুধু আপনিই এগুলো দেখেন। আগে ওই মানুষদের জিজ্ঞাসা করে নিন। মেসেজ আপনার ফোনের নিজস্ব অ্যাপে খোলে, আমরা কিছু পাঠাই না।</li>
      </ul>
    </Section>
    <Section title="পেমেন্ট">
      <ul>
        <li>অনলাইনে টাকা দেওয়া আপনার ইচ্ছা। পাতায় ডেমো লেখা থাকলে সবকিছু সাজানো: টাকার লেনদেন হয় না এবং কোনো পেমেন্ট কোম্পানির সাথে যোগাযোগ করা হয় না।</li>
        <li>আসল বা টেস্ট পেমেন্টের জন্য আমরা আপনার নাম, ইমেইল, মোবাইল নম্বর, টাকার পরিমাণ ও একটি রেফারেন্স পেমেন্ট কোম্পানি <strong>SSLCOMMERZ</strong>-কে পাঠাই। ডাক্তারের নাম বা কারণ পাঠাই না। কার্ড বা ওয়ালেটের তথ্য আপনি শুধু তাদের নিজস্ব পাতায় লেখেন, আমরা তা দেখি না।</li>
        <li>আমরা রেফারেন্স, টাকার পরিমাণ, অবস্থা, ব্যাংকের লেনদেন নম্বর ও সময় রাখি। ডাক্তার শুধু দেখেন টাকা দেওয়া হয়েছে কি না। অ্যাডমিনরা অ্যাপয়েন্টমেন্ট নম্বরসহ পেমেন্ট দেখেন, আপনার নাম নয়।</li>
        <li>হিসাবের জন্য পেমেন্টের তথ্য রাখতে হয়। অ্যাকাউন্ট মুছলে এগুলো আপনার সাথে কোনো সংযোগ ছাড়া রাখা হয়।</li>
      </ul>
    </Section>
    <Section title="কারা আপনার তথ্য পায়">
      <ul>
        <li><strong><AiProvider /></strong> এআই উত্তর তৈরির জন্য বেশিরভাগ চ্যাট বার্তা, একই কথোপকথনের সাম্প্রতিক কয়েকটি বার্তা এবং আপনার সম্মতি দেওয়া ছবি ও ল্যাব রিপোর্ট পায়।</li>
        <li><strong>Supabase</strong> আমাদের ডেটাবেস সংরক্ষণ করে।</li>
        <li><strong>OpenStreetMap সেবা</strong> ম্যাপ ও এলাকা অনুসন্ধানের তথ্য পায়।</li>
        <li><strong>আমাদের ইমেইল সেবাদাতা</strong> নিশ্চিতকরণ বা পাসওয়ার্ডের লিংক অথবা অ্যাপয়েন্টমেন্ট বা রক্তের অনুরোধের খবর পাঠানোর সময় আপনার ইমেইল ঠিকানা পায়। এসব ইমেইলে কোনো স্বাস্থ্য তথ্য, রক্তের গ্রুপ, কারও নাম বা অ্যাপয়েন্টমেন্টের সময় থাকে না।</li>
        <li><strong>আমাদের হোস্টিং সেবাদাতা</strong> ওয়েবসাইট চালায় এবং অল্প সময়ের জন্য কারিগরি লগ রাখতে পারে।</li>
      </ul>
      <p>এই প্রতিষ্ঠানগুলো বাংলাদেশের বাইরে তথ্য প্রক্রিয়া করতে পারে। আমরা আপনার তথ্য বিক্রি করি না বা বিজ্ঞাপনে ব্যবহার করি না।</p>
      <p><strong>আমাদের অ্যাডমিনরা</strong> আপনার নাম, ইমেইল, অ্যাকাউন্ট খোলার তারিখ এবং অ্যাকাউন্ট স্থগিত কি না তা দেখতে পারেন। অ্যাডমিন প্যানেল থেকে তাঁরা আপনার চ্যাট, ছবি বা স্বাস্থ্য প্রোফাইল খুলতে পারেন না। অ্যাপয়েন্টমেন্ট ও রক্তের অনুরোধের কতটুকু দেখতে পারেন তা উপরে লেখা আছে। কোনো অ্যাডমিন অ্যাকাউন্ট খুললে প্রতিবার তা রেকর্ড হয়।</p>
    </Section>
    <Section title="আপনার অধিকার">
      <p>এআই চ্যাট ছাড়াও আপনি ডাক্তার ও হাসপাতালের তালিকা ব্যবহার করতে পারেন। আমার প্রোফাইল পাতায় আপনি নিজের তথ্য সংশোধন করতে, তথ্যের কপি ডাউনলোড করতে বা অ্যাকাউন্ট মুছে ফেলতে পারেন। চ্যাট পাতায় চ্যাটের ইতিহাস মুছতে পারেন। সাইন ইন করতে না পারলে আপনার অ্যাকাউন্টের ইমেইল থেকে <ContactEmail /> ঠিকানায় লিখুন। আর ছবি না পাঠিয়ে যেকোনো সময় সম্মতি প্রত্যাহার করতে পারেন।</p>
    </Section>
    <Section title="কতদিন রাখি">
      <p>আপনি অ্যাকাউন্ট মুছে ফেলা পর্যন্ত আমরা তথ্য রাখি। ব্যাকআপ কপির মেয়াদ শেষ হলে সেগুলোও মুছে যায়।</p>
      <p>পাসওয়ার্ড পরিবর্তন বা অ্যাকাউন্ট মুছে ফেলার মতো ঘটনা আমাদের নিরাপত্তা লগে শুধু অ্যাকাউন্ট নম্বরসহ থাকে; নাম, ইমেইল বা স্বাস্থ্য তথ্য থাকে না। অ্যাকাউন্ট মুছে ফেলার পরও এগুলো থেকে যায়।</p>
    </Section>
    <Section title="নিরাপত্তা">
      <p>তথ্য আদান-প্রদান এনক্রিপ্ট করা, পাসওয়ার্ড হ্যাশ করা এবং প্রত্যেক রোগী শুধু নিজের তথ্য দেখতে পান। কোনো ব্যবস্থাই পুরোপুরি নিরাপদ নয়। কোনো তথ্য ফাঁস আপনার ওপর প্রভাব ফেললে আমরা আপনাকে জানাব।</p>
    </Section>
    <Section title="শিশু">
      <p>এই সেবা প্রাপ্তবয়স্কদের জন্য। ১৮ বছরের কম বয়সী কারও জন্য তার বাবা-মা বা অভিভাবক এটি ব্যবহার করবেন।</p>
    </Section>
    <Section title="যোগাযোগ">
      <p><ContactEmail /></p>
    </Section>
  </>
);

export default function PrivacyPage() {
  return (
    <LegalPage
      title="Privacy Policy"
      updated="25 December 2026"
      updatedBn="২৫ ডিসেম্বর ২০২৬"
      english={english}
      bangla={bangla}
    />
  );
}
