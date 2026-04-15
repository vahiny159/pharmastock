# exports.py

from openpyxl import Workbook
from flask import send_file
import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from datetime import datetime


# ============================================================
#           EXPORT MEDICAMENTS : EXCEL
# ============================================================
def export_medicaments_excel(medicaments):

    output = io.BytesIO()
    wb = Workbook()
    ws = wb.active
    ws.title = "Médicaments"

    ws.append(["Nom", "Dosage", "Forme", "Quantité", "Seuil", "Expiration"])

    for m in medicaments:
        ws.append([
            m["nom"], m["dosage"], m["forme"],
            m["quantite"], m["seuil"], m["date_expiration"]
        ])

    wb.save(output)
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name="medicaments.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


# ============================================================
#           EXPORT MEDICAMENTS : PDF
# ============================================================
def export_medicaments_pdf(medicaments):

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(2 * cm, 27 * cm, "Liste des médicaments")

    date_export = datetime.now().strftime("%d/%m/%Y %H:%M")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(2 * cm, 26.2 * cm, f"Export du : {date_export}")

    y = 25 * cm
    pdf.setFont("Helvetica", 9)

    for m in medicaments:
        line = (
            f"{m['nom']} — {m['dosage']} — {m['forme']} — "
            f"Stock: {m['quantite']} — Exp: {m['date_expiration']}"
        )
        pdf.drawString(2 * cm, y, line)
        y -= 0.7 * cm

        if y < 2 * cm:        # saut de page
            pdf.showPage()
            y = 27 * cm
            pdf.setFont("Helvetica", 9)

    pdf.save()
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="medicaments.pdf",
        mimetype="application/pdf"
    )


# ============================================================
#             EXPORT ALERTES : EXCEL
# ============================================================
def export_alertes_excel(perimes, expiration_proche, stock_faible):

    output = io.BytesIO()
    wb = Workbook()
    ws = wb.active
    ws.title = "Alertes"

    ws.append(["Type", "Nom", "Info"])

    for m in perimes:
        ws.append(["Périmé", m["nom"], f"Périmé depuis {m['jours']} jours"])

    for m in expiration_proche:
        ws.append(["Expiration proche", m["nom"], f"{m['jours']} jours restants"])

    for m in stock_faible:
        ws.append(["Stock faible", m["nom"], f"Stock {m['quantite']} / Seuil {m['seuil']}"])

    wb.save(output)
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name="alertes.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


# ============================================================
#             EXPORT ALERTES : PDF
# ============================================================
def export_alertes_pdf(perimes, expiration_proche, stock_faible):

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(2 * cm, 27 * cm, "Rapport des alertes")

    date_export = datetime.now().strftime("%d/%m/%Y %H:%M")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(2 * cm, 26.2 * cm, f"Export du : {date_export}")

    y = 25 * cm

    # --- Section : Médicaments périmés ---
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(2 * cm, y, "[!] Medicaments perimes")
    y -= 0.6 * cm

    pdf.setFont("Helvetica", 10)
    for m in perimes:
        if y < 2 * cm:
            pdf.showPage()
            y = 27 * cm
            pdf.setFont("Helvetica", 10)
        pdf.drawString(2 * cm, y, f"- {m['nom']} (perime depuis {m['jours']} jours)")
        y -= 0.6 * cm

    y -= 0.8 * cm
    if y < 4 * cm:
        pdf.showPage()
        y = 27 * cm

    # --- Section : Expiration proche ---
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(2 * cm, y, "[~] Expiration proche")
    y -= 0.6 * cm

    pdf.setFont("Helvetica", 10)
    for m in expiration_proche:
        if y < 2 * cm:
            pdf.showPage()
            y = 27 * cm
            pdf.setFont("Helvetica", 10)
        pdf.drawString(2 * cm, y, f"- {m['nom']} ({m['jours']} jours restants)")
        y -= 0.6 * cm

    y -= 0.8 * cm
    if y < 4 * cm:
        pdf.showPage()
        y = 27 * cm

    # --- Section : Stock faible ---
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(2 * cm, y, "[-] Stock faible")
    y -= 0.6 * cm

    pdf.setFont("Helvetica", 10)
    for m in stock_faible:
        if y < 2 * cm:
            pdf.showPage()
            y = 27 * cm
            pdf.setFont("Helvetica", 10)
        pdf.drawString(2 * cm, y, f"- {m['nom']} : {m['quantite']} / seuil {m['seuil']}")
        y -= 0.6 * cm

    pdf.save()
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="alertes.pdf",
        mimetype="application/pdf"
    )
