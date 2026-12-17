import pandas as pd

m = pd.read_csv("data_manifests/manifest.csv")
m["folder"] = m["path"].str.rsplit("/", n=1).str[0]
d = m[m.duplicated("sha256", keep=False)]

print("duplicated rows:", len(d), "| distinct hashes:", d["sha256"].nunique())
print(d["folder"].value_counts())
print("empty files:", (d["size"] == 0).sum())
print(d.sort_values("sha256").head(10).to_string())