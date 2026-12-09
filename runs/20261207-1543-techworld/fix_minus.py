import json, re
from pathlib import Path

findings_path = Path("projects/techworld/analysis/findings.json")
text = findings_path.read_text(encoding="utf-8")

# Replace hyphen-minus before digits with Unicode minus (−) in display strings
# Pattern: (-<digit>) or (=-<digit>) in text
text = re.sub(r'(?<=[^a-zA-Z_":/])(-)([\d])', r'−\2', text)
# Also handle r=- patterns (pearson/r correlation)
text = text.replace("r=-0,", "r=−0,")

findings_path.write_text(text, encoding="utf-8")
print("Done. Sample check:")

# verify it's valid JSON still
data = json.loads(findings_path.read_text(encoding="utf-8"))
print(f"  sections: {len(data['sections'])}, answer length: {len(data['answer'])}")
