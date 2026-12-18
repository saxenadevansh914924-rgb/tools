from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import fitz
import qrcode
import streamlit as st
from PIL import Image
from pypdf import PdfReader, PdfWriter


st.set_page_config(page_title="PDF & QR Studio", page_icon="📄", layout="wide")

st.markdown(
    """
    <style>
    /* Hide the top-right Deploy control across Streamlit toolbar versions. */
    .stDeployButton,
    [data-testid="stAppDeployButton"],
    header [data-testid="stAppDeployButton"],
    button[title="Deploy"] {
        display: none !important;
        visibility: hidden !important;
    }

    /* Remove Streamlit's branding link from the three-dot menu only. */
    div[role="menu"] a[href*="streamlit.io"],
    [data-testid="stMainMenu"] a[href*="streamlit.io"] {
        display: none !important;
        visibility: hidden !important;
    }

    *, *::before, *::after { box-sizing: border-box; }
    img, canvas, video, iframe { max-width: 100%; }
    [data-testid="stAppViewContainer"],
    [data-testid="stMain"],
    [data-testid="stMainBlockContainer"] { min-width: 0; }

    @media (max-width: 768px) {
        /* Streamlit's mobile toolbar overlaps content when the top gap is too small. */
        [data-testid="stMain"] > div:first-child {
            padding-top: 1.25rem;
        }
        [data-testid="stMainBlockContainer"] {
            padding: 1.5rem 1rem 2rem;
            max-width: 100%;
        }
        h1 { font-size: clamp(1.45rem, 6vw, 1.8rem) !important; line-height: 1.2; }
        h2, h3 { font-size: 1.2rem !important; }
        p, label, [data-testid="stCaption"] { overflow-wrap: anywhere; }
        [data-testid="stFileUploader"] { width: 100%; min-width: 0; }
        [data-testid="stFileUploader"] section { padding: 0.7rem; }
        [data-testid="stFileUploader"] button { max-width: 100%; white-space: normal; }
        [data-testid="stDownloadButton"], [data-testid="stButton"] { width: 100%; }
        [data-testid="stDownloadButton"] button,
        [data-testid="stButton"] button {
            width: 100%; min-height: 2.75rem; white-space: normal;
        }
        /* Keep compact option groups readable instead of forcing one long row. */
        [data-testid="stRadio"] [role="radiogroup"] {
            flex-wrap: wrap;
            gap: 0.35rem 0.75rem;
        }
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
            overflow-wrap: anywhere;
        }
        [data-testid="stSidebar"] [data-testid="stRadio"] label {
            min-height: 2.6rem;
            align-items: center;
        }
    }

    @media (max-width: 420px) {
        [data-testid="stMain"] > div:first-child { padding-top: 1.4rem; }
        [data-testid="stMainBlockContainer"] { padding: 1.5rem 0.7rem 1.5rem; }
        [data-testid="stFileUploader"] small { font-size: 0.75rem; }
        [data-testid="stSlider"] { padding-left: 0.1rem; padding-right: 0.1rem; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("📄 PDF & QR Studio")
st.caption("Merge and split PDFs, convert images, and create QR codes — right in your browser.")

st.sidebar.title("PDF & QR Studio")
selected_tool = st.sidebar.radio(
    "Choose a tool",
    ["Merge PDFs", "Split PDF", "Image to PDF", "PDF to Images", "Compress File", "QR Code"],
)


def make_pdf_download(writer: PdfWriter) -> bytes:
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


def format_size(size: int) -> str:
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.2f} MB"


def parse_page_range(value: str, page_count: int) -> list[int]:
    """Parse 1-based ranges like '1-3, 5' and return zero-based page indexes."""
    if not value.strip():
        raise ValueError("Enter a page range, such as 1-3 or 1, 3, 5-7.")
    selected: list[int] = []
    try:
        for part in value.split(","):
            part = part.strip()
            if not part:
                raise ValueError
            if "-" in part:
                bounds = part.split("-")
                if len(bounds) != 2:
                    raise ValueError
                start, end = (int(bound.strip()) for bound in bounds)
                if start > end:
                    raise ValueError
                pages = range(start, end + 1)
            else:
                pages = [int(part)]
            for page_number in pages:
                if page_number < 1 or page_number > page_count:
                    raise ValueError
                if page_number - 1 not in selected:
                    selected.append(page_number - 1)
    except ValueError:
        raise ValueError(
            f"Invalid page range. Use page numbers from 1 to {page_count}, "
            "such as 1-3 or 1, 3, 5-7."
        )
    return selected


if selected_tool == "Merge PDFs":
    st.subheader("Merge PDF files")
    files = st.file_uploader(
        "Choose PDFs in the order you want them merged",
        type=["pdf"],
        accept_multiple_files=True,
        key="merge_files",
    )
    if files:
        if len(files) < 2:
            st.info("Add at least two PDF files to merge.")
        else:
            st.write("Merge order:")
            for index, file in enumerate(files, start=1):
                st.write(f"{index}. {file.name}")
            if st.button("Merge PDFs", type="primary", key="merge_button"):
                try:
                    writer = PdfWriter()
                    for file in files:
                        writer.append(PdfReader(BytesIO(file.getvalue())))
                    st.session_state["merged_pdf"] = make_pdf_download(writer)
                except Exception as exc:
                    st.error(f"Could not merge these PDFs: {exc}")
            if st.session_state.get("merged_pdf"):
                st.download_button(
                    "Download merged PDF",
                    data=st.session_state["merged_pdf"],
                    file_name="merged.pdf",
                    mime="application/pdf",
                    key="download_merged",
                )

elif selected_tool == "Split PDF":
    st.subheader("Split a PDF")
    source = st.file_uploader("Choose a PDF to split", type=["pdf"], key="split_file")
    if source:
        try:
            reader = PdfReader(BytesIO(source.getvalue()))
            page_count = len(reader.pages)
            st.caption(f"This PDF has {page_count} page(s). Page numbers start at 1.")
            mode = st.radio(
                "Split option",
                ["Extract a page range", "Save every page separately"],
                horizontal=True,
                key="split_mode",
            )
            if mode == "Extract a page range":
                page_range = st.text_input(
                    "Page range", placeholder="Example: 1-3 or 1, 3, 5-7", key="page_range"
                )
                if st.button("Create PDF", type="primary", key="range_button"):
                    try:
                        selected = parse_page_range(page_range, page_count)
                        writer = PdfWriter()
                        for page_index in selected:
                            writer.add_page(reader.pages[page_index])
                        st.session_state["split_pdf"] = make_pdf_download(writer)
                        st.session_state["split_name"] = "split_pages.pdf"
                    except ValueError as exc:
                        st.error(str(exc))
            else:
                if st.button("Split into individual pages", type="primary", key="all_pages_button"):
                    try:
                        archive = BytesIO()
                        with ZipFile(archive, "w", ZIP_DEFLATED) as zipped:
                            for index, page in enumerate(reader.pages, start=1):
                                writer = PdfWriter()
                                writer.add_page(page)
                                zipped.writestr(f"page_{index}.pdf", make_pdf_download(writer))
                        st.session_state["split_pdf"] = archive.getvalue()
                        st.session_state["split_name"] = "split_pages.zip"
                    except Exception as exc:
                        st.error(f"Could not split this PDF: {exc}")
            if st.session_state.get("split_pdf"):
                is_zip = st.session_state["split_name"].endswith(".zip")
                st.download_button(
                    "Download split files",
                    data=st.session_state["split_pdf"],
                    file_name=st.session_state["split_name"],
                    mime="application/zip" if is_zip else "application/pdf",
                    key="download_split",
                )
        except Exception as exc:
            st.error(f"Could not read this PDF: {exc}")

elif selected_tool == "Image to PDF":
    st.subheader("Convert images to PDF")
    images = st.file_uploader(
        "Choose images in the order you want them in the PDF",
        type=["png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff"],
        accept_multiple_files=True,
        key="images_to_pdf",
    )
    if images:
        st.caption(f"{len(images)} image(s) selected. Each image will be placed on its own PDF page.")
        if st.button("Convert to PDF", type="primary", key="images_to_pdf_button"):
            try:
                converted = []
                for uploaded in images:
                    image = Image.open(BytesIO(uploaded.getvalue()))
                    if image.mode != "RGB":
                        if image.mode in ("RGBA", "LA") or "transparency" in image.info:
                            rgba = image.convert("RGBA")
                            background = Image.new("RGB", rgba.size, "white")
                            background.paste(rgba, mask=rgba.getchannel("A"))
                            image = background
                        else:
                            image = image.convert("RGB")
                    converted.append(image.copy())
                output = BytesIO()
                converted[0].save(output, format="PDF", save_all=True, append_images=converted[1:])
                st.session_state["images_pdf"] = output.getvalue()
            except Exception as exc:
                st.error(f"Could not convert these images: {exc}")
        if st.session_state.get("images_pdf"):
            st.download_button(
                "Download PDF",
                data=st.session_state["images_pdf"],
                file_name="images.pdf",
                mime="application/pdf",
                key="download_images_pdf",
            )

elif selected_tool == "PDF to Images":
    st.subheader("Convert PDF pages to images")
    pdf_source = st.file_uploader("Choose a PDF to convert", type=["pdf"], key="pdf_to_images")
    if pdf_source:
        dpi = st.slider("Image quality (DPI)", min_value=72, max_value=300, value=150, step=24)
        if st.button("Convert pages to PNG", type="primary", key="pdf_to_images_button"):
            try:
                pdf = fitz.open(stream=pdf_source.getvalue(), filetype="pdf")
                if pdf.page_count == 0:
                    st.error("This PDF has no pages to convert.")
                else:
                    archive = BytesIO()
                    with ZipFile(archive, "w", ZIP_DEFLATED) as zipped:
                        scale = dpi / 72
                        for index, page in enumerate(pdf, start=1):
                            pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                            zipped.writestr(f"page_{index}.png", pixmap.tobytes("png"))
                    st.session_state["pdf_images_zip"] = archive.getvalue()
            except Exception as exc:
                st.error(f"Could not convert this PDF: {exc}")
        if st.session_state.get("pdf_images_zip"):
            st.download_button(
                "Download PNG images (ZIP)",
                data=st.session_state["pdf_images_zip"],
                file_name="pdf_pages.zip",
                mime="application/zip",
                key="download_pdf_images",
            )

elif selected_tool == "Compress File":
    st.subheader("Compress a PDF or image")
    size_col, unit_col = st.columns([2, 1])
    with size_col:
        target_size = st.number_input("Target file size", min_value=10.0, value=500.0, step=50.0)
    with unit_col:
        target_unit = st.selectbox("Unit", ["KB", "MB"], index=0)
    target_bytes = int(target_size * (1024 if target_unit == "KB" else 1024 * 1024))
    file_type = st.radio("File type", ["PDF", "Image"], horizontal=True, key="compress_type")
    if file_type == "PDF":
        compress_file = st.file_uploader("Choose a PDF", type=["pdf"], key="compress_pdf_file")
        if compress_file:
            original = compress_file.getvalue()
            st.caption(f"Original size: {format_size(len(original))}")
            st.caption("If structural compression cannot reach the target, pages are rasterized; this can reduce quality and remove selectable text.")
            if st.button("Compress PDF to target", type="primary", key="compress_pdf_button"):
                try:
                    pdf = fitz.open(stream=original, filetype="pdf")
                    output = BytesIO()
                    pdf.save(output, garbage=4, deflate=True, clean=True)
                    compressed_pdf = output.getvalue()
                    if len(compressed_pdf) > target_bytes:
                        # Rasterize progressively at lower resolution and JPEG quality
                        # until the requested size is reached or the minimum is tried.
                        for dpi, jpeg_quality in [(180, 70), (144, 65), (120, 60), (96, 55), (72, 45), (60, 35)]:
                            raster_pdf = fitz.open()
                            scale = dpi / 72
                            for page in pdf:
                                page_rect = page.rect
                                pixmap = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                                jpeg_bytes = pixmap.tobytes("jpeg", jpg_quality=jpeg_quality)
                                raster_page = raster_pdf.new_page(width=page_rect.width, height=page_rect.height)
                                raster_page.insert_image(raster_page.rect, stream=jpeg_bytes)
                            raster_output = BytesIO()
                            raster_pdf.save(raster_output, garbage=4, deflate=True)
                            compressed_pdf = raster_output.getvalue()
                            if len(compressed_pdf) <= target_bytes:
                                break
                    st.session_state["compressed_file"] = compressed_pdf
                    st.session_state["compressed_name"] = "compressed_" + compress_file.name
                    st.session_state["compressed_original_size"] = len(original)
                    st.session_state["compress_target_met"] = len(compressed_pdf) <= target_bytes
                except Exception as exc:
                    st.error(f"Could not compress this PDF: {exc}")
    else:
        compress_file = st.file_uploader(
            "Choose an image", type=["png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff"],
            key="compress_image_file",
        )
        if compress_file:
            original = compress_file.getvalue()
            st.caption(f"Original size: {format_size(len(original))}")
            if st.button("Compress image to target", type="primary", key="compress_image_button"):
                try:
                    image = Image.open(BytesIO(original)).convert("RGB")
                    compressed_image = b""
                    for max_width in [3200, 2400, 1600, 1200, 800, 600, 400]:
                        working = image
                        if working.width > max_width:
                            new_height = round(working.height * max_width / working.width)
                            working = working.resize((max_width, new_height), Image.Resampling.LANCZOS)
                        for quality in [85, 75, 65, 55, 45, 35, 25, 20]:
                            output = BytesIO()
                            working.save(output, format="JPEG", quality=quality, optimize=True)
                            compressed_image = output.getvalue()
                            if len(compressed_image) <= target_bytes:
                                break
                        if len(compressed_image) <= target_bytes:
                            break
                    st.session_state["compressed_file"] = compressed_image
                    st.session_state["compressed_name"] = compress_file.name.rsplit(".", 1)[0] + "_compressed.jpg"
                    st.session_state["compressed_original_size"] = len(original)
                    st.session_state["compress_target_met"] = len(compressed_image) <= target_bytes
                except Exception as exc:
                    st.error(f"Could not compress this image: {exc}")
    if st.session_state.get("compressed_file"):
        compressed = st.session_state["compressed_file"]
        original_size = st.session_state.get("compressed_original_size", 0)
        st.caption(f"Compressed size: {format_size(len(compressed))}")
        if st.session_state.get("compress_target_met"):
            st.success(f"Target reached: {target_size:g} {target_unit} or less.")
        else:
            st.warning("The target was too small to reach with these compression settings. Download the smallest result produced.")
        if original_size and len(compressed) < original_size:
            saved = (1 - len(compressed) / original_size) * 100
            st.success(f"File size reduced by {saved:.1f}%.")
        elif original_size:
            st.info("This file did not get smaller with these compression settings.")
        st.download_button(
            "Download compressed file",
            data=compressed,
            file_name=st.session_state["compressed_name"],
            mime="application/pdf" if st.session_state["compressed_name"].lower().endswith(".pdf") else "image/jpeg",
            key="download_compressed",
        )

elif selected_tool == "QR Code":
    st.subheader("Create a QR code")
    qr_text = st.text_area("Text or URL", placeholder="https://example.com", key="qr_text")
    qr_label = st.text_input("Image filename", value="qr_code.png", key="qr_filename")
    if st.button("Generate QR code", type="primary", key="qr_button"):
        if not qr_text.strip():
            st.warning("Enter some text or a URL first.")
        else:
            qr = qrcode.QRCode(box_size=10, border=4)
            qr.add_data(qr_text.strip())
            qr.make(fit=True)
            image = qr.make_image(fill_color="black", back_color="white")
            output = BytesIO()
            image.save(output, format="PNG")
            st.session_state["qr_image"] = output.getvalue()
    if st.session_state.get("qr_image"):
        st.image(st.session_state["qr_image"], caption="Your QR code", width=260)
        filename = qr_label.strip() or "qr_code.png"
        if not filename.lower().endswith(".png"):
            filename += ".png"
        st.download_button(
            "Download QR code",
            data=st.session_state["qr_image"],
            file_name=filename,
            mime="image/png",
            key="download_qr",
        )


