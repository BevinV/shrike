"""Local stand-in for the Unstructured API's /general/v0/general, backed by the open-source `unstructured` library,
so parse-bench's unstructured_fast / unstructured_hi_res pipelines run without the hosted service.
    python serve.py PORT [WORKERS]"""
import sys, tempfile
from typing import List, Optional
from fastapi import FastAPI, File, Form, UploadFile
import uvicorn
from unstructured.partition.pdf import partition_pdf
from unstructured.staging.base import elements_to_dicts

app = FastAPI()


@app.post("/general/v0/general")
async def general(files: UploadFile = File(...), strategy: str = Form("auto"), languages: Optional[List[str]] = Form(None),
                  include_page_breaks: bool = Form(False), starting_page_number: int = Form(1),
                  coordinates: bool = Form(False)):
    data = await files.read()
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(data); f.flush()
        els = partition_pdf(filename=f.name, strategy=strategy, languages=languages or ["eng"],
                            include_page_breaks=include_page_breaks, starting_page_number=starting_page_number,
                            infer_table_structure=(strategy == "hi_res"))
    out = elements_to_dicts(els)
    if not coordinates:
        for e in out:
            e.get("metadata", {}).pop("coordinates", None)
    return out


if __name__ == "__main__":
    uvicorn.run("serve:app", host="127.0.0.1", port=int(sys.argv[1]), log_level="warning", workers=int(sys.argv[2]) if len(sys.argv) > 2 else 1)
