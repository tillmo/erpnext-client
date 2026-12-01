# The website's newsletter form calls the guest endpoint newsletter.subscribe, so it stays open.
# Bots fill the form with strangers' addresses; they all browse in English, while the German visitors
# the form is meant for get the confirmation in German. Until the form has a CAPTCHA, accept sign-ups
# from German browsers only (frappe.lang follows Accept-Language; without one it is the site's "de").
# A scanner also probes the endpoint with addresses on domains reserved for examples and tests
# (RFC 2606/6761), which cannot receive mail: the confirmation would bounce and leave four send_mail
# Error Logs behind. Both are refused before the mail is queued (Till/Claude, 2026-11-15 and 2026-11-29).
if frappe.form_dict.get("cmd") == "frappe.email.doctype.newsletter.newsletter.subscribe":
    if not (frappe.lang or "").startswith("de"):
        frappe.throw("Anmeldung derzeit nicht moeglich.")
    labels = (frappe.form_dict.get("email") or "").strip().lower().rpartition("@")[2].split(".")
    if labels[-1] in ("example", "test", "invalid", "localhost") or ".".join(labels[-2:]) in ("example.com", "example.net", "example.org"):
        frappe.throw("Bitte eine gueltige E-Mail-Adresse angeben.")
