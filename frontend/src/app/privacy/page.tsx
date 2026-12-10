import type { Metadata } from "next";

import { LegalSection, LegalShell } from "@/components/LegalShell";
import { legalConfig, legalLinkClass } from "@/lib/legal";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description:
    "How ClipForge AI collects, uses, stores, and deletes data when you turn a YouTube video into vertical Reels.",
};

export default function PrivacyPage() {
  return (
    <LegalShell
      title="Privacy Policy"
      intro={`This policy explains what ${legalConfig.brandName} collects when you use our website and video clipping service, why we collect it, who processes it, and the choices you have.`}
    >
      <LegalSection title="1. Who we are">
        <p>
          {legalConfig.legalName} (&quot;{legalConfig.brandName}&quot;,
          &quot;we&quot;, &quot;us&quot;, or &quot;our&quot;) is an independent
          software product operated from {legalConfig.registeredAddress}. We
          provide an AI-assisted service that turns a YouTube video you submit
          into short vertical clips with captions.
        </p>
        <p>
          For privacy questions, requests, or complaints, contact us at{" "}
          <a className={legalLinkClass} href={`mailto:${legalConfig.supportEmail}`}>
            {legalConfig.supportEmail}
          </a>
          .
        </p>
      </LegalSection>

      <LegalSection title="2. Information we collect">
        <p>We collect only what is needed to run the service:</p>
        <ul className="list-disc space-y-2 pl-5 marker:text-[#ccff55]/50">
          <li>
            <strong className="font-semibold text-white/70">Video URL and metadata.</strong>{" "}
            The YouTube URL you paste, plus publicly available metadata such as
            the title, duration, uploader, and thumbnail.
          </li>
          <li>
            <strong className="font-semibold text-white/70">Media and derived files.</strong>{" "}
            The downloaded video and audio, the transcript and word timings, clip
            selections, generated MP4s, caption files, previews, and posters.
          </li>
          <li>
            <strong className="font-semibold text-white/70">Job information.</strong>{" "}
            A random job ID, processing status, progress messages, errors, and
            the time each stage started or finished.
          </li>
          <li>
            <strong className="font-semibold text-white/70">Payment information.</strong>{" "}
            Razorpay processes your payment. We receive and store the Razorpay
            order ID, payment ID, amount, currency, payment status, and the
            payment method category. We do not receive or store your full card
            number, UPI PIN, CVV, or bank credentials.
          </li>
          <li>
            <strong className="font-semibold text-white/70">Technical and security logs.</strong>{" "}
            Standard server logs may include your IP address, browser and device
            information, request timestamps, and error diagnostics.
          </li>
          <li>
            <strong className="font-semibold text-white/70">Support messages.</strong>{" "}
            Information you choose to send us by email, including any payment
            IDs or screenshots.
          </li>
        </ul>
        <p>
          We do not require an account, password, or phone number to use the
          service. We do not sell personal data, and we do not use your content
          to build advertising profiles.
        </p>
      </LegalSection>

      <LegalSection title="3. How we use information">
        <ul className="list-disc space-y-2 pl-5 marker:text-[#ccff55]/50">
          <li>Download the video you submitted and generate the clips you requested.</li>
          <li>Transcribe audio, select moments, render captions, and create previews.</li>
          <li>Create, verify, and reconcile Razorpay orders and payments.</li>
          <li>Display job status, secure access to a job, and let you download your files.</li>
          <li>Prevent fraud, abuse, unauthorized access, and service overload.</li>
          <li>Provide support, diagnose failures, and improve reliability.</li>
          <li>Comply with applicable law and enforce our Terms &amp; Conditions.</li>
        </ul>
        <p>
          Where Indian law requires a legal basis, we rely on your consent when
          you submit a video or request a service, the performance of the service
          you requested, our legitimate need to secure and improve the service,
          and our legal obligations. You may withdraw consent by contacting us,
          but we may then be unable to provide the service.
        </p>
      </LegalSection>

      <LegalSection title="4. Who processes data for us">
        <p>
          We share data only with service providers that help us operate the
          product, and only for the purposes described above:
        </p>
        <ul className="list-disc space-y-2 pl-5 marker:text-[#ccff55]/50">
          <li>
            <strong className="font-semibold text-white/70">Groq</strong> processes
            the extracted audio to produce word-level transcription through
            Whisper.
          </li>
          <li>
            <strong className="font-semibold text-white/70">DeepSeek</strong>{" "}
            receives the transcript and video title to select clips and draft hook
            headlines.
          </li>
          <li>
            <strong className="font-semibold text-white/70">Razorpay</strong>{" "}
            processes payments and related fraud checks under its own privacy
            policy.
          </li>
          <li>
            <strong className="font-semibold text-white/70">Hosting and storage providers</strong>{" "}
            run the API, store job files, and deliver the website.
          </li>
        </ul>
        <p>
          These providers may process data outside India. Where required, we rely
          on contractual and legal safeguards for cross-border transfers. We may
          also disclose information if required by law, a court order, or a lawful
          government request, or to protect the rights, safety, and security of
          our users or the service.
        </p>
        <p>
          {legalConfig.brandName} is not affiliated with YouTube, Google, Groq,
          DeepSeek, or Razorpay. Your use of those services is also governed by
          their own terms and privacy policies.
        </p>
      </LegalSection>

      <LegalSection title="5. Cookies and local storage">
        <p>
          We use essential browser storage to remember the random access token
          for your active job, so you can refresh the page or return to your
          clips. We do not use advertising cookies or third-party analytics
          cookies. Razorpay Checkout may set its own cookies or similar storage
          during payment; those are controlled by Razorpay.
        </p>
        <p>
          You can clear this storage in your browser at any time. Clearing it
          may prevent you from reopening a job from the same browser.
        </p>
      </LegalSection>

      <LegalSection title="6. How long we keep data">
        <p>
          Job media is kept while the job remains available so you can preview
          and download your clips, and for a reasonable period afterwards to
          resolve support issues. We may delete older jobs when storage is
          limited. Payment and transaction records may be retained for longer
          where required by tax, accounting, fraud-prevention, or other laws.
        </p>
        <p>
          You can ask us to delete a job and its generated media at any time by
          emailing{" "}
          <a className={legalLinkClass} href={`mailto:${legalConfig.supportEmail}`}>
            {legalConfig.supportEmail}
          </a>{" "}
          with the job link or payment ID. We will delete the files we control,
          except where we must keep a record by law.
        </p>
      </LegalSection>

      <LegalSection title="7. Security">
        <p>
          We use HTTPS in transit, random per-job access tokens, server-side
          storage of API keys, and access controls on our systems. No internet
          service is completely secure. Please do not submit confidential,
          sensitive, or unlawful material, and keep your job link private.
        </p>
      </LegalSection>

      <LegalSection title="8. Your rights">
        <p>
          Subject to applicable law, including the Digital Personal Data
          Protection Act, 2023, you may request access to your personal data,
          correction of inaccurate data, erasure, withdrawal of consent, and
          nomination of another person to exercise your rights. You may also
          raise a grievance with us.
        </p>
        <p>
          Send requests to{" "}
          <a className={legalLinkClass} href={`mailto:${legalConfig.supportEmail}`}>
            {legalConfig.supportEmail}
          </a>
          . We may ask for reasonable information to verify the request and will
          respond within the time required by law.
        </p>
      </LegalSection>

      <LegalSection title="9. Children">
        <p>
          The service is intended for users who are 18 years or older. We do not
          knowingly collect personal data from children. If you believe a child
          has used the service, contact us and we will take appropriate action.
        </p>
      </LegalSection>

      <LegalSection title="10. Changes to this policy">
        <p>
          We may update this policy as the service or the law changes. The
          &quot;Last updated&quot; date at the top shows the current version.
          Material changes will be posted on this page, and continued use after
          an update means you accept the revised policy.
        </p>
      </LegalSection>

      <LegalSection title="11. Grievance Officer">
        <p>
          Grievance Officer, {legalConfig.legalName}
          <br />
          Email:{" "}
          <a className={legalLinkClass} href={`mailto:${legalConfig.supportEmail}`}>
            {legalConfig.supportEmail}
          </a>
          <br />
          Location: {legalConfig.registeredAddress}
        </p>
        <p>
          We aim to acknowledge complaints promptly and resolve them within 30
          days. If you are not satisfied, you may use the remedies available
          under applicable Indian law, including approaching the Data Protection
          Board of India where it has jurisdiction.
        </p>
      </LegalSection>
    </LegalShell>
  );
}
