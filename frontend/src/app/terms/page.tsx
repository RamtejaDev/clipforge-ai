import type { Metadata } from "next";

import { LegalSection, LegalShell } from "@/components/LegalShell";
import { legalConfig, legalLinkClass } from "@/lib/legal";

export const metadata: Metadata = {
  title: "Terms & Conditions",
  description:
    "The terms that govern your use of ClipForge AI, including content rights, payments, acceptable use, and liability.",
};

export default function TermsPage() {
  return (
    <LegalShell
      title="Terms & Conditions"
      intro={`These terms govern your access to and use of ${legalConfig.brandName}. By using the website or buying a video pack, you agree to them. Please read them before submitting a video.`}
    >
      <LegalSection title="1. The service">
        <p>
          {legalConfig.brandName} is an AI-assisted video editing service. You
          paste a public YouTube URL, and we download the source, transcribe the
          audio, select three moments, crop them to 9:16, add captions and a hook
          banner, and produce vertical MP4 files. You can preview all three clips
          free with a watermark. A one-time payment of {legalConfig.price} unlocks
          clean, watermark-free downloads for that video pack.
        </p>
        <p>
          Processing times, output quality, and clip length vary with the source
          video, language, and third-party services. The service is not a
          substitute for your own editorial, legal, or copyright review.
        </p>
      </LegalSection>

      <LegalSection title="2. Eligibility and your responsibilities">
        <p>
          You must be at least 18 years old and legally able to enter into a
          contract. You agree to use the service only for lawful purposes and in
          compliance with YouTube&apos;s terms, copyright law, and the rights of
          any person appearing in the video.
        </p>
        <p>
          You are solely responsible for the video you submit and for how you use
          the generated clips. You confirm that you own the video or have all
          permissions, licences, and consents needed to download, edit,
          transcribe, and publish it, including consent from people who appear in
          it. We may refuse or remove content that we believe infringes rights or
          violates the law.
        </p>
      </LegalSection>

      <LegalSection title="3. Your content and licence to us">
        <p>
          You retain ownership of the source video and any rights you hold in it.
          To provide the service, you grant us a limited, non-exclusive,
          worldwide, royalty-free licence to download, store, copy, transcribe,
          analyse, edit, render, and display your submitted video and the
          resulting files solely for operating, supporting, and improving the
          service. This licence ends when the job files are deleted, except for
          backups and records we must keep by law.
        </p>
        <p>
          Subject to your rights in the source material and to the extent
          permitted by law, we grant you a non-exclusive, worldwide, royalty-free
          licence to use, reproduce, and publish the generated clips. We do not
          guarantee that any clip is free of third-party claims, and you remain
          responsible for clearing rights before publishing.
        </p>
      </LegalSection>

      <LegalSection title="4. Acceptable use">
        <p>You must not use {legalConfig.brandName} to:</p>
        <ul className="list-disc space-y-2 pl-5 marker:text-[#ccff55]/50">
          <li>upload or process content you do not have the right to use;</li>
          <li>
            create or distribute illegal, defamatory, harassing, hateful,
            sexually exploitative, or child sexual abuse material;
          </li>
          <li>
            violate anyone&apos;s privacy, publicity, or intellectual property
            rights;
          </li>
          <li>
            distribute malware, spam, or deceptive content, or impersonate another
            person or organisation;
          </li>
          <li>
            bypass payment, access another user&apos;s job, probe or breach our
            security, scrape the service, or overload our systems;
          </li>
          <li>
            reverse engineer, copy, resell, or provide the service to third parties
            as your own product; or
          </li>
          <li>violate any applicable law or the terms of a third-party platform.</li>
        </ul>
        <p>
          We may suspend or terminate access, refuse a job, or remove content if
          we reasonably believe these rules have been broken.
        </p>
      </LegalSection>

      <LegalSection title="5. AI-generated output">
        <p>
          Transcripts, translations, captions, clip selection, and hook headlines
          are generated automatically and may contain errors, omissions, or
          mistranscriptions, particularly for Telugu, Hindi, code-mixed, or noisy
          audio. Review every clip before publishing. We do not guarantee a
          particular level of views, engagement, virality, revenue, or audience
          growth.
        </p>
      </LegalSection>

      <LegalSection title="6. Payments and pricing">
        <p>
          The price for one video pack is {legalConfig.price} (Indian Rupees),
          unless a different price is displayed at checkout. Payment is requested
          only after your clips have been generated, and one payment unlocks all
          three clean downloads for that pack. There is no subscription and no
          recurring charge.
        </p>
        <p>
          Payments are processed by Razorpay. The amount displayed at checkout is
          the total amount charged; applicable taxes, if any, are included in that
          amount. We do not receive or store your full card number, UPI PIN, CVV,
          or bank credentials. A payment is successful only when Razorpay confirms
          it to us. If a payment is deducted but the download is not unlocked,
          contact us with the payment ID and we will resolve it.
        </p>
        <p>
          We may change prices for future packs. A change does not affect a pack
          you have already paid for. Refunds are governed by our{" "}
          <a className={legalLinkClass} href="/refund">
            Refund Policy
          </a>
          .
        </p>
      </LegalSection>

      <LegalSection title="7. Third-party services">
        <p>
          The service depends on YouTube, Groq, DeepSeek, Razorpay, and hosting
          providers. Their availability, terms, and privacy policies apply to
          their part of the process. We are not responsible for outages,
          decisions, or content moderation by those providers. {legalConfig.brandName}{" "}
          is not affiliated with YouTube, Google, Groq, DeepSeek, or Razorpay.
        </p>
      </LegalSection>

      <LegalSection title="8. Availability and changes">
        <p>
          We aim to keep the service available, but we may change, suspend, or
          discontinue features, impose limits, or perform maintenance without
          notice. Jobs may fail because of an unavailable source video, a
          third-party outage, or a processing error. If a job fails before
          payment, no payment is taken. We may delete old job files as described
          in our{" "}
          <a className={legalLinkClass} href="/privacy">
            Privacy Policy
          </a>
          .
        </p>
      </LegalSection>

      <LegalSection title="9. Disclaimers">
        <p>
          To the maximum extent permitted by law, the service is provided
          &quot;as is&quot; and &quot;as available&quot;, without warranties of
          merchantability, fitness for a particular purpose, non-infringement, or
          uninterrupted availability. Nothing in these terms excludes a warranty
          or right that cannot be excluded under applicable consumer law.
        </p>
      </LegalSection>

      <LegalSection title="10. Limitation of liability">
        <p>
          To the maximum extent permitted by law, we are not liable for indirect,
          incidental, special, consequential, or punitive damages, or for lost
          profits, revenue, views, data, or business opportunity, arising from
          your use of the service. Our total aggregate liability arising out of or
          relating to a video pack will not exceed the amount you paid for that
          pack.
        </p>
        <p>
          Nothing in these terms limits liability that cannot be limited under
          applicable law, including your statutory consumer rights.
        </p>
      </LegalSection>

      <LegalSection title="11. Indemnity">
        <p>
          To the extent permitted by law, you agree to indemnify and hold us
          harmless from claims, losses, and reasonable legal costs arising from
          content you submit, your use of the generated clips, or your breach of
          these terms or third-party rights.
        </p>
      </LegalSection>

      <LegalSection title="12. Governing law and disputes">
        <p>
          These terms are governed by the laws of India. Subject to applicable
          consumer law, disputes will be subject to the exclusive jurisdiction of
          the courts of competent jurisdiction in India. Before starting formal
          proceedings, please contact us so we can try to resolve the issue.
        </p>
      </LegalSection>

      <LegalSection title="13. Changes to these terms">
        <p>
          We may update these terms from time to time. The &quot;Last
          updated&quot; date at the top shows the current version. Continued use
          of the service after an update means you accept the revised terms. If
          you do not agree, stop using the service.
        </p>
      </LegalSection>

      <LegalSection title="14. Contact">
        <p>
          {legalConfig.legalName}
          <br />
          Email:{" "}
          <a className={legalLinkClass} href={`mailto:${legalConfig.supportEmail}`}>
            {legalConfig.supportEmail}
          </a>
          <br />
          Location: {legalConfig.registeredAddress}
        </p>
      </LegalSection>
    </LegalShell>
  );
}
