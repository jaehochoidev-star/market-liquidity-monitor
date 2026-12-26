from pathlib import Path
import json, shutil
from collector import validate
def build(output=Path("dist")):
    output=Path(output)
    data=json.loads(Path("data/history.json").read_text(encoding="utf-8"))
    validate(data)
    output.mkdir(parents=True,exist_ok=True)
    for name in ("index.html","style.css","app.js"):
        shutil.copyfile(Path("site")/name,output/name)
    (output/"data").mkdir(exist_ok=True)
    shutil.copyfile("data/history.json",output/"data/history.json")
    (output/".nojekyll").touch()
if __name__=="__main__": build()
