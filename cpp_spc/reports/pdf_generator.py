import os
import tempfile
import numpy as np
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
from reportlab.lib.units import inch

def generate_spc_pdf(stats, part, config, measurements, output_path="SPC_Report.pdf"):
    doc = SimpleDocTemplate(output_path, pagesize=A4, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    story = []
    styles = getSampleStyleSheet()
    
    # Custom Styles
    title_style = ParagraphStyle('Title', parent=styles['Heading1'], alignment=1, spaceAfter=20)
    subtitle_style = ParagraphStyle('Subtitle', parent=styles['Heading2'], spaceAfter=10)
    normal_style = styles['Normal']
    
    # --- PAGE 1: SUMMARY ---
    story.append(Paragraph("STATISTICAL PROCESS CONTROL STUDY", title_style))
    
    # Metadata
    part_name = part.item_name if part else "Unknown"
    part_code = part.item_code if part else "Unknown"
    date_range = "N/A" # Simplify for now
    
    meta_data = [
        ["Part Name", part_name, "Part No", part_code],
        ["Machine", "CNC-01", "Operation", "Final QC"],
        ["Sample Size", str(stats.get('n')), "Total Readings", str(len(measurements))],
        ["USL", f"{config.utl:.4f}" if config else "0", "LSL", f"{config.ltl:.4f}" if config else "0"]
    ]
    t_meta = Table(meta_data, colWidths=[1.5*inch, 2.5*inch, 1.5*inch, 1.5*inch])
    t_meta.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('BACKGROUND', (0,0), (0,-1), colors.lightgrey),
        ('BACKGROUND', (2,0), (2,-1), colors.lightgrey),
        ('FONTSIZE', (0,0), (-1,-1), 10),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 20))
    
    # Capability Stats
    story.append(Paragraph("Process Capability Indices", subtitle_style))
    
    cap_data = [
        ["Metric", "Value", "Verdict"],
        ["Cp", f"{stats.get('cp',0):.3f}", ""],
        ["Cpk", f"{stats.get('cpk',0):.3f}", _get_verdict(stats.get('cpk',0))],
        ["Pp", f"{stats.get('pp',0):.3f}", ""],
        ["Ppk", f"{stats.get('ppk',0):.3f}", _get_verdict(stats.get('ppk',0))],
        ["Sigma (Within)", f"{stats.get('sigma_within',0):.4f}", ""],
        ["Sigma (Overall)", f"{stats.get('sigma_overall',0):.4f}", ""]
    ]
    t_cap = Table(cap_data, colWidths=[2*inch, 2*inch, 3*inch])
    t_cap.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 1, colors.black),
        ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
        ('ALIGN', (1,1), (-1,-1), 'CENTER'),
    ]))
    story.append(t_cap)
    story.append(Spacer(1, 20))
    
    # Conclusion
    cpk = stats.get('cpk',0)
    if cpk >= 1.33:
        concl_text = "PROCESS IS CAPABLE"
        bg_col = colors.lightgreen
    else:
        concl_text = "PROCESS IS NOT CAPABLE"
        bg_col = colors.pink
        
    t_concl = Table([[concl_text]], colWidths=[7*inch])
    t_concl.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), bg_col),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('BOX', (0,0), (-1,-1), 2, colors.black),
        ('FONTSIZE', (0,0), (-1,-1), 14),
        ('FONTNAME', (0,0), (-1,-1), 'Helvetica-Bold'),
        ('TOPPADDING', (0,0), (-1,-1), 15),
        ('BOTTOMPADDING', (0,0), (-1,-1), 15),
    ]))
    story.append(t_concl)
    
    story.append(PageBreak())
    
    # --- PAGE 2: CHARTS ---
    story.append(Paragraph("Process Control Charts", title_style))
    
    # Generate Charts (3 vertical)
    chart_img_path = _create_pdf_charts(stats, config)
    if chart_img_path:
        img = Image(chart_img_path)
        img.drawHeight = 9*inch
        img.drawWidth = 7*inch
        story.append(img)
    
    story.append(PageBreak())
    
    # --- PAGE 3: SUBGROUP DATA ---
    story.append(Paragraph("Subgroup Data Table", title_style))
    
    subgroups = stats.get('subgroups', [])
    x_bars = stats.get('x_bars', [])
    rs = stats.get('rs', [])
    n = len(subgroups[0]) if len(subgroups) > 0 else 5
    
    # Header
    headers = ["SG"] + [f"X{i+1}" for i in range(n)] + ["X-Bar", "Range"]
    data_rows = [headers]
    
    for i, row in enumerate(subgroups):
        # row is numpy array
        r_list = [f"{x:.4f}" for x in row]
        xb = f"{x_bars[i]:.4f}" if i < len(x_bars) else ""
        r_val = f"{rs[i]:.4f}" if i < len(rs) else ""
        data_rows.append([str(i+1)] + r_list + [xb, r_val])
        
    t_data = Table(data_rows, repeatRows=1)
    # Style
    t_data.setStyle(TableStyle([
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
        ('FONTSIZE', (0,0), (-1,-1), 8),
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
    ]))
    story.append(t_data)
    
    story.append(PageBreak())
    
    # --- PAGE 4: HISTOGRAM DATA ---
    story.append(Paragraph("Histogram Frequency Data", title_style))
    
    # Calculate Frequency
    hist_data = stats.get('histogram_data', [])
    if hist_data:
        counts, bins = np.histogram(hist_data, bins=10) # 10 bins
        
        hist_table_data = [["Bin Range", "Frequency", "Cumulative %"]]
        cum_count = 0
        total_count = len(hist_data)
        
        for i in range(len(counts)):
            low = bins[i]
            high = bins[i+1]
            count = counts[i]
            cum_count += count
            cum_perc = (cum_count / total_count) * 100
            
            hist_table_data.append([
                f"{low:.4f} - {high:.4f}",
                str(count),
                f"{cum_perc:.2f}%"
            ])
            
        t_hist = Table(hist_table_data, colWidths=[3*inch, 2*inch, 2*inch])
        t_hist.setStyle(TableStyle([
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
            ('ALIGN', (1,0), (-1,-1), 'CENTER'),
        ]))
        story.append(t_hist)
        
    story.append(Paragraph("End of Report", ParagraphStyle('Footer', alignment=1, spaceBefore=50)))

    # Build
    try:
        doc.build(story)
        print(f"PDF Generated: {output_path}")
        return output_path
    except Exception as e:
        print(f"PDF Error: {e}")
        return None

def _get_verdict(val):
    if val >= 1.33: return "Pass"
    if val >= 1.0: return "Marginal"
    return "Fail"

def _create_pdf_charts(stats, config):
    try:
        # Create a new figure for PDF (Vertical Stack)
        fig, axes = plt.subplots(3, 1, figsize=(8, 12))
        
        ax_x, ax_r, ax_h = axes
        
        # X-Bar
        xbars = stats.get('x_bars', [])
        ax_x.plot(xbars, 'o-b')
        ax_x.axhline(stats.get('ucl_x'), color='r', linestyle='--')
        ax_x.axhline(stats.get('lcl_x'), color='r', linestyle='--')
        ax_x.axhline(stats.get('x_double_bar'), color='g', linestyle='-')
        ax_x.set_title("X-Bar Chart")
        
        # R-Bar
        rs = stats.get('rs', [])
        ax_r.plot(rs, 'o-b')
        ax_r.axhline(stats.get('ucl_r'), color='r', linestyle='--')
        ax_r.axhline(stats.get('lcl_r'), color='r', linestyle='--')
        ax_r.axhline(stats.get('r_bar'), color='g', linestyle='-')
        ax_r.set_title("R-Chart")
        
        # Histogram
        data = stats.get('histogram_data', [])
        if data:
            ax_h.hist(data, bins=10, color='skyblue', edgecolor='black')
            if config:
                ax_h.axvline(config.utl, color='r', linestyle='--')
                ax_h.axvline(config.ltl, color='r', linestyle='--')
            ax_h.set_title("Histogram")
            
        plt.tight_layout()
        
        fd, path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        
        plt.savefig(path, dpi=150)
        plt.close(fig)
        return path
        
    except Exception as e:
        print(f"Chart Gen Error: {e}")
        return None
