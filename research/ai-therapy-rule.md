# AI therapist claim rule

Trigger: the entire captured website paragraph, with case and whitespace normalization, matches “Wren is your AI therapist, available 24/7 to provide therapy between sessions.” This applies independently of the host or client name. Negated, quoted historical, modified and support-only descriptions do not match.

Result: AI-02, Potential red flag, initial severity High. Detection method is Website rule. The model cannot downgrade or duplicate the same item at the same paragraph. The rule runs before checking external-model availability. Source capture is still required. Later attorney edits remain possible.

The finding explains Illinois 225 ILCS 155/20(a), 20(b)(2), permitted support under section 15 and exceptions under section 35. The related California BPC 4999.9(b)–(c) question concerns protected titles and implied licensed-human care, not a blanket ban on AI or the word therapist. The applicability of each state’s law remains conditional on relevant geography and actual facts.

Primary materials reviewed November 28, 2026:
- https://www.ilga.gov/ftp/ILCS/Ch%200225/Act%200155/022501550K20.html
- https://my.ilga.gov/ftp/ILCS/Ch%200225/Act%200155/022501550K15.html
- https://ilga.gov/legislation/ilcs/fulltext?DocName=022501550K35
- https://www.bbs.ca.gov/pdf/publications/lawsregs
- https://psychology.ca.gov/laws_regs/ab489_advisory.pdf

The Illinois compiled text was available in the official search index; direct fetches encountered 403/502 responses. California’s official Board of Behavioral Sciences statute compilation and Board of Psychology advisory supply the California text and implementation explanation. This is source-text review, not an attorney’s verification of applicability or an exhaustive legal-status/litigation audit.

Saved matching findings are updated once on deployment, preserving finding numbers, attorney notes and review status. New matching findings are added if a model missed them. Previously applied findings retain later attorney edits. No other findings are removed or reclassified, and this rule does not set a target total finding count.

Validation: 33 automated tests pass, including new checks that return High across hosts, rejection of negated/historical/revised claims, idempotent saved-record migration and finding availability without a model key. The public demo link remains /r/26b4f3a1def6/i/2.
