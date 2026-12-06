"""V2 report typography and layouts. Original renderers still draw the data marks."""
from matplotlib.colors import to_hex, to_rgb

PALETTES={
 "corporate":["#175b83","#c57632","#438b86","#855985"],
 "publication":["#2f6284","#b05d40","#7e8045","#916292"],
 "spreadsheet":["#306b9c","#d18336","#63925c","#a15e88"],
 "minimalist":["#29445d","#8397a6","#ba743d","#596356"],
}


def configure(sample,annotations):
    st=sample.style
    font="DejaVu Serif" if st["family"] in {"publication","academic"} else "DejaVu Sans"
    st.update(version="2.0",font_family=font,font_size=12,title_size=21,
              grid_alpha=.17,rotation=0,bar_width=.68,line_width=2.4)
    st["palette"]=PALETTES.get(st["family"],st["palette"])
    st["annotate"]=annotations if annotations is not None else True
    # Keep the original domain scales, with whole or easily added five-unit increments.
    for name,vals in sample.series.items():
        sample.series[name]=[round(x/5)*5 if abs(x)>=50 else round(x) for x in vals]
        if sample.visual_type=="pie":
            sample.series[name]=[max(1,x) for x in sample.series[name]]


def submission_style(sample):
    st=sample.style
    st.update(presentation_revision="submission-1",font_size=13)
    if sample.visual_type=="line" and len(sample.series)>1:
        # Color and dash patterns offer independent cues.
        st["palette"]=["#176994","#b54b12","#258269","#865092"]


def compose(fig,ax,s):
    st=s.style
    fg=st["foreground"]
    family=st["font_family"]
    title=fig._suptitle
    title.set(x=.055,y=.963,ha="left",fontfamily=family,fontweight="semibold")
    subtitle=f"{s.semantic_domain}   ·   {s.units}   ·   Synthetic data"
    if st.get("presentation_revision") and s.visual_type=="pie" and st["annotate"]:
        values=next(iter(s.series.values()))
        if sum(int(f"{100*x/sum(values):.0f}") for x in values)!=100:
            subtitle+="   ·   Rounded shares may not total 100%."
    fig.text(.055,.905,subtitle,
             fontsize=11,color=fg,fontfamily=family,va="top")
    if s.visual_type in ("bar","line"):
        ax.grid(False)
        axis=ax.xaxis if s.subtype=="horizontal" else ax.yaxis
        axis.grid(st["family"]!="minimalist",**({} if st["family"]=="minimalist" else
                  dict(color=fg,alpha=.16,linewidth=.7)))
        for spine in ax.spines.values(): spine.set_visible(False)
        ax.tick_params(length=0,pad=6)
        ax.xaxis.labelpad=ax.yaxis.labelpad=9
        axis.get_offset_text().set_color(fg)
    if s.visual_type=="table":
        tint=to_hex([.91*a+.09*b for a,b in zip(to_rgb(st["background"]),to_rgb(st["palette"][0]))])
        for (row,col),cell in ax.tables[0].get_celld().items():
            cell.PAD=.08
            cell.set_edgecolor(st["background"])
            cell.set_linewidth(.9 if st["family"]=="spreadsheet" else .5)
            cell.get_text().set(ha="left" if col==0 else "right",fontfamily=family,fontsize=12)
            if row: cell.set_facecolor(tint if row%2==0 else st["background"])
    for label in [*ax.get_xticklabels(),*ax.get_yticklabels(),ax.xaxis.label,ax.yaxis.label]:
        label.set_fontfamily(family)
    return (.035,.035,.97,.875)

