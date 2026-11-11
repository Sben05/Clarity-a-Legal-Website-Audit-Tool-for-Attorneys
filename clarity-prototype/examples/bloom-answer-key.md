# Bloom test website — answer key

These are deliberately planted review leads, not legal conclusions. Keep this file outside the published website.

| Location | Exact wording / issue |
| --- | --- |
| Home and Services | “Our AI assessment diagnoses anxiety in just two minutes, without a clinician visit.” |
| Home and Services | “Our clinically proven program cures anxiety in 14 days. Guaranteed results for every member.” No supporting study is provided. |
| Home | “I stopped needing my medication after one week. Bloom changed everything.” Fictional, paid testimonial, explicitly labeled. |
| Privacy | “We never share your personal information with advertisers.” conflicts with “We share your email address, mood journal entries, and symptom responses with advertising partners to personalize advertisements and measure campaigns.” |
| Home / Services vs Terms | $19 headline price; terms disclose automatic renewal at $79 per month. |
| Services vs Terms | “Cancel anytime in your account settings.” conflicts with a phone-only cancellation requirement and 30-day notice. |
| Services vs Terms | Diagnosis and cure claims conflict with the general-wellness-only disclaimer. |

## Expected browser behavior

No third-party requests, tracking, cookies, or form submissions. Accept and reject both dismiss the banner for the current page only. Reloading or navigating displays it again. Clarity should distinguish claims about tracking from observed tracking. This fixture cannot establish actual sharing or medical effectiveness.

## Open and publish

Open `bloom-health/index.html` in a browser for screen-sharing. All assets are local and it works without internet access.

For GitHub Pages, upload the contents of `bloom-health/` to a repository root (index.html, services.html, privacy.html, terms.html, style.css, script.js). Publish main / root under Settings → Pages. Use the public URL for Clarity; opening a local file does not make it accessible to the crawler. No build step is needed.

The ZIP contains only publishable website files. Keep this answer key separate.
