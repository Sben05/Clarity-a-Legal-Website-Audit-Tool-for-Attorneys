"use client";
import { InfoSheet } from "./ui";

export default function CookieGuide({ compact = false }: { compact?: boolean }) {
  return <InfoSheet label={compact ? "Tracking check" : "Tracking method"} title="How tracking is checked">
    <div className="cookie-guide-body">
      <p>Clarity records external browser requests and cookies, then compares observed companies with the captured privacy policy.</p>
      <ol className="consent-steps">
        <li><b>Before choice</b><span>Load the page without selecting a consent option.</span></li>
        <li><b>After accept</b><span>Accept optional cookies.</span></li>
        <li><b>After reject</b><span>Reject optional cookies.</span></li>
        <li><b>Privacy signal</b><span>Send Global Privacy Control (GPC).</span></li>
        <li><b>Test typing</b><span>Enter fictional text without submitting the form.</span></li>
      </ol>
      <p>Each condition uses a fresh browser session. Unsupported or incomplete tests are reported separately.</p>
      <h3>Limits</h3>
      <p>Some request types are blocked by Clarity. Logged-in pages and server-side tracking are not checked. Browser observations do not establish how a recipient uses data.</p>
    </div>
  </InfoSheet>;
}
