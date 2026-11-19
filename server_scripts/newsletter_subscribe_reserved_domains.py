# The website's newsletter form calls the guest endpoint newsletter.subscribe, so it stays open. A scanner
# probes it every few days with addresses on domains reserved for examples and tests (RFC 2606/6761),
# which cannot receive mail: the confirmation bounces and leaves four send_mail Error Logs behind.
# Refuse those addresses before the mail is queued (installed by Till/Claude, 2026-11-15).
if frappe.form_dict.get("cmd") == "frappe.email.doctype.newsletter.newsletter.subscribe":
    labels = (frappe.form_dict.get("email") or "").strip().lower().rpartition("@")[2].split(".")
    if labels[-1] in ("example", "test", "invalid", "localhost") or ".".join(labels[-2:]) in ("example.com", "example.net", "example.org"):
        frappe.throw("Bitte eine gueltige E-Mail-Adresse angeben.")
