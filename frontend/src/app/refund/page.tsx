import type { Metadata } from "next";

import { LegalSection, LegalShell } from "@/components/LegalShell";
import { legalConfig, legalLinkClass } from "@/lib/legal";

export const metadata: Metadata = {
  title: "Refund Policy",
  description:
    "When ClipForge AI refunds a ₹49 video pack, how to request a refund, and how long it takes.",
};

export default function RefundPage() {
  return (
    <LegalShell
      title="Refund Policy"
      intro={`${legalConfig.brandName} sells a one-time digital video pack. Because you can preview every clip free before paying, we keep refunds limited to cases where the paid download was not delivered correctly.`}
    >
      <LegalSection title="1. What you are buying">
        <p>
          One payment of {legalConfig.price} unlocks the clean,
          watermark-free downloads for the three clips generated in a single
          video pack. It is a one-time purchase, not a subscription, and it does
          not cover future videos.
        </p>
        <p>
          All three clips are available to preview with a watermark before the
          payment button appears. Please review the framing, captions, language,
          and story selection before paying, because the preview shows the same
          edit you will download without the watermark.
        </p>
      </LegalSection>

      <LegalSection title="2. When we will refund">
        <p>We will refund the {legalConfig.price} pack price if:</p>
        <ul className="list-disc space-y-2 pl-5 marker:text-[#ccff55]/50">
          <li>
            your payment was captured by Razorpay, but the clean downloads were
            not unlocked, and our support team cannot resolve it within{" "}
            {legalConfig.responseTime};
          </li>
          <li>you were charged twice for the same video pack;</li>
          <li>
            you were charged for a payment you did not authorise, after we verify
            the transaction with Razorpay; or
          </li>
          <li>
            we cannot deliver the three clean files because of a fault on our side.
          </li>
        </ul>
      </LegalSection>

      <LegalSection title="3. When we will not refund">
        <p>We do not refund a completed pack because:</p>
        <ul className="list-disc space-y-2 pl-5 marker:text-[#ccff55]/50">
          <li>you changed your mind after the clean files were unlocked;</li>
          <li>
            you are unhappy with the creative choices, caption wording, accent,
            clip length, or the number of views the clips receive;
          </li>
          <li>
            the free preview contained the same issue you are reporting, including
            an automatic transcription or translation error;
          </li>
          <li>
            you do not own the source video, your account is restricted, or a
            platform removes the content for copyright or policy reasons;
          </li>
          <li>
            the source video is unavailable, private, age-restricted, or
            region-blocked and no pack was generated or charged;
          </li>
          <li>
            a download fails because of your device, browser, storage, or internet
            connection, and we provide a working alternative; or
          </li>
          <li>
            {legalConfig.brandName} cannot guarantee virality, engagement,
            monetisation, or any particular business result.
          </li>
        </ul>
        <p>
          If a job fails before completion, you are not asked to pay, so no refund
          is needed. If money was still deducted in that situation, contact us and
          we will investigate.
        </p>
      </LegalSection>

      <LegalSection title="4. How to request a refund">
        <p>
          Email{" "}
          <a className={legalLinkClass} href={`mailto:${legalConfig.supportEmail}`}>
            {legalConfig.supportEmail}
          </a>{" "}
          within 7 days of the payment. Please include:
        </p>
        <ul className="list-disc space-y-2 pl-5 marker:text-[#ccff55]/50">
          <li>the Razorpay payment ID and order ID, if available;</li>
          <li>the job link or the YouTube URL you submitted;</li>
          <li>a short description of the problem; and</li>
          <li>a screenshot or screen recording, if it helps explain the issue.</li>
        </ul>
        <p>
          We may ask for reasonable information to verify the payment and the
          problem. Do not send your full card number, UPI PIN, CVV, or passwords.
        </p>
      </LegalSection>

      <LegalSection title="5. How long it takes">
        <p>
          We aim to respond to refund requests within {legalConfig.responseTime}.
          If approved, we initiate the refund to the original payment method
          through Razorpay. Razorpay and your bank usually complete the credit in
          5–7 business days, though some banks take longer. We do not deduct a
          processing fee from an approved refund.
        </p>
        <p>
          Refunds are made in Indian Rupees to the original payment method. We
          cannot send a refund to a different card, UPI ID, or bank account.
        </p>
      </LegalSection>

      <LegalSection title="6. Chargebacks">
        <p>
          Please contact us before raising a chargeback so we can fix the problem
          faster. If you file a chargeback, we may share the order and delivery
          records with Razorpay and the bank. Fraudulent or abusive chargebacks
          may result in suspension of access.
        </p>
      </LegalSection>

      <LegalSection title="7. Your statutory rights">
        <p>
          Nothing in this policy limits any right you have under the Consumer
          Protection Act, 2019, or other applicable Indian law. If you believe
          your complaint has not been resolved, you may contact the appropriate
          consumer forum or the National Consumer Helpline.
        </p>
      </LegalSection>

      <LegalSection title="8. Contact">
        <p>
          {legalConfig.legalName}
          <br />
          Email:{" "}
          <a className={legalLinkClass} href={`mailto:${legalConfig.supportEmail}`}>
            {legalConfig.supportEmail}
          </a>
          <br />
          Support hours: {legalConfig.supportHours}
          <br />
          Location: {legalConfig.registeredAddress}
        </p>
      </LegalSection>
    </LegalShell>
  );
}
