"""Build a review sheet of actual exported questions and source images."""
import argparse
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from matplotlib import get_data_path
from dataset_factory.qa.dataset import read_lines


def preview(folder, path):
    rows=list(read_lines(folder/"questions.jsonl"))
    operations=["stack","percent","difference","pie_gap","interval","row_max"]
    if rows[0]["schema_version"]=="2.0":
        chosen=[next(row for row in rows if row["template_id"]==op+"_v2")
                for op in ("lookup","higher","difference","pie_gap","groups","pair_share")]
    else:
        chosen=[next(row for row in rows if row["template_id"]==op+"_v1") for op in operations]
    sheet=Image.new("RGB",(1440,3*645),"#ecf0f4")
    draw=ImageDraw.Draw(sheet)
    font_path=Path(get_data_path())/"fonts"/"ttf"/"DejaVuSans.ttf"
    font=ImageFont.truetype(str(font_path),18)
    for index,row in enumerate(chosen):
        x=(index%2)*720
        y=(index//2)*645
        with Image.open(folder/row["image_path"]) as image:
            image.thumbnail((697,455),Image.Resampling.LANCZOS)
            sheet.paste(image,(x+(720-image.width)//2,y+5))
        label=f"{row['visual_type'].upper()}  ·  {row['question_category']}  ·  {row['sample_id']}"
        draw.text((x+12,y+470),label,font=font,fill="#41536d")
        draw.multiline_text((x+12,y+503),"\n".join(textwrap.wrap(row["question"],64)),font=font,fill="#172030")
        draw.text((x+12,y+606),f"Answer: {row['display_answer']} {row['answer_unit'] or ''}".strip(),font=font,fill="#125739")
        print(row["sample_id"],row["question"],"=>",ascii(row["answer"]),row["answer_unit"])
    sheet.save(path)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    preview(args.folder,args.output)

