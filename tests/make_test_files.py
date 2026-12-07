"""
tests/make_test_files.py - Creates the logo, the demo paper and test PDFs.

Run once from the project folder:
    python tests/make_test_files.py

Creates:
  assets/logo.png                 - app logo
  assets/sample_paper.pdf         - SYNTHETIC demo paper (used by "Load sample paper")
  tests/data/paper_nlp.pdf        - second SYNTHETIC paper (no future-work section)
  tests/data/scanned.pdf          - image-only PDF (simulates a scanned paper)
  tests/data/corrupted.pdf        - broken PDF file
  tests/data/not_a_pdf.pdf        - text file renamed to .pdf

The two papers are invented for testing only; they are clearly labelled as
synthetic and are not real publications.
"""

import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
DATA = ROOT / "tests" / "data"

SYNTHETIC_NOTE = ("<i>Synthetic sample paper created to demonstrate ResearchMate AI. "
                  "It is not a real publication; all names and numbers are invented.</i>")


def make_logo():
    """Blue rounded square with an open-book symbol and 'RM'."""
    size = 256
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=56, fill=(31, 95, 191, 255))
    # open book
    draw.polygon([(40, 70), (124, 88), (124, 190), (40, 172)], fill=(255, 255, 255, 255))
    draw.polygon([(132, 88), (216, 70), (216, 172), (132, 190)], fill=(220, 232, 250, 255))
    for offset in (0, 22, 44, 66):
        draw.line([(56, 98 + offset), (110, 110 + offset)], fill=(31, 95, 191, 255), width=5)
    # small "AI" spark on the right page
    try:
        font = ImageFont.truetype("arialbd.ttf", 54)
    except OSError:
        font = ImageFont.load_default()
    draw.text((146, 104), "AI", font=font, fill=(31, 95, 191, 255))
    image.save(ASSETS / "logo.png")


def build_paper(path: Path, title: str, authors: str, sections: list):
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Paragraph(authors, styles["Normal"]),
             Spacer(1, 6), Paragraph(SYNTHETIC_NOTE, styles["Normal"]), Spacer(1, 12)]
    for item in sections:
        if item == "PAGEBREAK":
            story.append(PageBreak())
        elif isinstance(item, list):  # a table
            story.append(Table(item))
            story.append(Spacer(1, 8))
        else:
            heading, text = item
            if heading:
                story.append(Paragraph(heading, styles["Heading2"]))
            for paragraph in text.split("\n\n"):
                story.append(Paragraph(paragraph, styles["BodyText"]))
                story.append(Spacer(1, 4))
    SimpleDocTemplate(str(path), pagesize=A4, title=title).build(story)


def make_sample_paper():
    build_paper(
        ASSETS / "sample_paper.pdf",
        "LeafLite: A Lightweight Convolutional Neural Network for Plant Leaf Disease "
        "Detection on Low-Cost Mobile Devices",
        "A. Researcher, B. Scholar - Department of Computer Science (fictional)",
        [
            ("Abstract",
             "Plant diseases reduce crop yield and farmers in rural areas often lack access to "
             "experts. Existing deep learning models for leaf disease detection are accurate "
             "but too large for low-cost smartphones. This paper proposes LeafLite, a "
             "lightweight convolutional neural network (CNN) that uses depthwise separable "
             "convolutions and knowledge distillation. On the LeafScan-5K dataset, LeafLite "
             "reaches 94.2% accuracy with only 1.1 million parameters and runs in 38 ms per "
             "image on a budget Android phone."),
            ("1. Introduction",
             "Early detection of plant leaf diseases is essential for food security. Manual "
             "inspection is slow and requires trained experts, who are rarely available in "
             "villages. The research problem addressed in this paper is that accurate CNN "
             "models such as ResNet-50 contain more than 25 million parameters and cannot run "
             "offline on inexpensive phones.\n\n"
             "The objectives of this study are: (1) to design a CNN with fewer than 2 million "
             "parameters, (2) to keep accuracy within 2 percentage points of a large teacher "
             "model, and (3) to achieve inference below 50 ms on a low-cost device.\n\n"
             "We investigate two research questions. RQ1: Can knowledge distillation transfer "
             "the accuracy of ResNet-50 to a small student network? RQ2: How much accuracy is "
             "lost when the model is quantised to 8-bit integers?"),
            ("2. Related Work",
             "MobileNetV2 and EfficientNet-B0 are popular efficient architectures. Earlier "
             "leaf-disease studies mostly used transfer learning with VGG16 or ResNet-50, which "
             "achieve high accuracy but are too slow on mobile hardware."),
            "PAGEBREAK",
            ("3. Methodology",
             "LeafLite contains six blocks of depthwise separable convolutions followed by "
             "global average pooling and a softmax classifier. We train it with knowledge "
             "distillation: a ResNet-50 teacher (pre-trained on ImageNet and fine-tuned on our "
             "data) provides soft labels with temperature T = 4, combined with the standard "
             "cross-entropy loss (alpha = 0.7).\n\n"
             "Data augmentation includes random rotation, horizontal flipping and colour "
             "jitter. After training, the model is converted to TensorFlow Lite and quantised "
             "to 8-bit integers (post-training quantisation)."),
            ("4. Dataset",
             "We use LeafScan-5K, a dataset collected by the authors containing 5,000 leaf "
             "images of tomato and potato plants in 5 classes: healthy, early blight, late "
             "blight, leaf mould and mosaic virus. Images were taken with smartphone cameras "
             "in real fields. The data is split into 70% training, 15% validation and 15% "
             "testing."),
            ("5. Experimental Setup",
             "Training used the Adam optimiser with learning rate 0.001, batch size 32 and 40 "
             "epochs on a single NVIDIA T4 GPU (Google Colab). Inference time was measured on a "
             "budget Android phone with 3 GB RAM. Evaluation metrics are accuracy, macro "
             "F1-score, model size (MB) and inference latency (ms)."),
            "PAGEBREAK",
            ("6. Results",
             "Table 1 compares LeafLite with baseline models on the LeafScan-5K test set."),
            [["Model", "Accuracy (%)", "Macro F1", "Parameters", "Latency (ms)"],
             ["ResNet-50 (teacher)", "95.8", "0.953", "25.6 M", "410"],
             ["MobileNetV2", "93.1", "0.925", "3.5 M", "61"],
             ["LeafLite (no distillation)", "91.7", "0.909", "1.1 M", "36"],
             ["LeafLite (distilled)", "94.2", "0.937", "1.1 M", "38"],
             ["LeafLite (distilled, int8)", "93.6", "0.931", "1.1 M", "21"]],
            ("",
             "Knowledge distillation improved LeafLite accuracy by 2.5 percentage points "
             "(answering RQ1). 8-bit quantisation reduced latency from 38 ms to 21 ms with only "
             "a 0.6 point accuracy drop (answering RQ2). The model file is 1.3 MB after "
             "quantisation. Most errors occurred between early blight and late blight, which "
             "look similar in poor lighting."),
            ("7. Discussion and Limitations",
             "LeafLite shows that small models can approach the accuracy of large networks. "
             "However, the study has limitations: the dataset covers only two crops and five "
             "classes, all images were collected in a single region, and performance under "
             "very low light was not evaluated."),
            ("8. Conclusion and Future Work",
             "We presented LeafLite, a 1.1 M parameter CNN that achieves 94.2% accuracy for "
             "leaf disease detection and runs in real time on budget phones. In future work we "
             "plan to extend the dataset to more crops and regions, add an explainability "
             "module (Grad-CAM) to show farmers which leaf areas indicate disease, and run a "
             "field trial with farmers to measure real-world usefulness."),
        ],
    )


def make_nlp_paper():
    build_paper(
        DATA / "paper_nlp.pdf",
        "Classifying Student Course Feedback: TF-IDF with Logistic Regression versus "
        "Fine-Tuned DistilBERT",
        "C. Student, D. Guide - Institute of Technology (fictional)",
        [
            ("Abstract",
             "Universities collect thousands of free-text course feedback comments every "
             "semester. Reading them manually is slow. We compare a classical pipeline "
             "(TF-IDF features with logistic regression) against a fine-tuned DistilBERT "
             "transformer for classifying comments as positive, neutral or negative. "
             "DistilBERT reaches a macro F1 of 0.86 versus 0.78 for TF-IDF, but needs 40 times "
             "more training time."),
            ("1. Introduction",
             "The aim of this work is to find out whether a transformer model is worth its "
             "extra cost for small institutional feedback datasets. Faculty members need fast, "
             "automatic summaries of student opinions."),
            ("2. Method",
             "Comments were lower-cased and cleaned. Model A uses TF-IDF unigrams and bigrams "
             "(10,000 features) with L2-regularised logistic regression. Model B fine-tunes "
             "DistilBERT-base for 3 epochs with learning rate 2e-5 and batch size 16."),
            "PAGEBREAK",
            ("3. Data",
             "The FeedbackSet-3K corpus contains 3,000 anonymised comments labelled by two "
             "annotators (Cohen's kappa 0.81): 1,450 positive, 820 neutral and 730 negative. "
             "We use 5-fold cross-validation."),
            ("4. Results",
             "TF-IDF + logistic regression: accuracy 81.0%, macro F1 0.78, training time 4 "
             "seconds. DistilBERT: accuracy 87.5%, macro F1 0.86, training time 160 seconds on "
             "a T4 GPU. The neutral class was hardest for both models."),
            ("5. Conclusion",
             "DistilBERT is clearly more accurate, while TF-IDF is far cheaper and still "
             "reasonable when no GPU is available. Institutions should choose based on their "
             "computing resources."),
        ],
    )


def make_scanned_pdf():
    """A PDF whose page is only an image of text -> no extractable text."""
    image = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(image)
    for row in range(30):
        draw.line([(120, 150 + row * 48), (1100, 150 + row * 48)], fill=(60, 60, 60), width=6)
    buffer = io.BytesIO()
    image.save(buffer, format="PDF")
    (DATA / "scanned.pdf").write_bytes(buffer.getvalue())


def main():
    ASSETS.mkdir(exist_ok=True)
    DATA.mkdir(parents=True, exist_ok=True)
    make_logo()
    make_sample_paper()
    make_nlp_paper()
    make_scanned_pdf()
    # Starts like a PDF but the rest is garbage -> cannot be opened.
    (DATA / "corrupted.pdf").write_bytes(b"%PDF-1.7\n" + bytes(range(256)) * 20)
    (DATA / "not_a_pdf.pdf").write_text("This is just a text file renamed to .pdf\n")
    print("Created test files in", ASSETS, "and", DATA)


if __name__ == "__main__":
    sys.exit(main())
