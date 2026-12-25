import Navbar from "@/components/Navbar";
import HeroSection from "@/components/HeroSection";
import ServicesSection from "@/components/ServicesSection";
import AiAssistantSection from "@/components/AiAssistantSection";
import DoctorSearchSection from "@/components/DoctorSearchSection";
import BloodDonorSection from "@/components/BloodDonorSection";
import HealthcareFeatureSection from "@/components/HealthcareFeatureSection";
import CtaAndFooter from "@/components/CtaAndFooter";

export default function Home() {
  return (
    <div className="min-h-screen bg-[#F4D8CC] sm:p-4 lg:p-8">
      <div className="mx-auto max-w-[1440px] overflow-hidden bg-[#FFFFFF] shadow-2xl sm:rounded-[2.25rem]">
        <Navbar />
        <main>
          <HeroSection />
          <ServicesSection />
          <AiAssistantSection />
          <DoctorSearchSection />
          <BloodDonorSection />
          <HealthcareFeatureSection />
        </main>
        <CtaAndFooter />
      </div>
    </div>
  );
}
