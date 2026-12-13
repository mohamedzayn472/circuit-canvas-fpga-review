"""Draft PR only. Exercise isolated copies after the normal report has been produced."""
import hashlib, json, pathlib, shutil, subprocess, sys, tempfile
P = pathlib.Path
ctx = json.loads(P("fpga_review_bundle/review.json").read_text())["ci_context"]
base, head, target = [ctx[k] for k in ("expected_base_sha","expected_head_sha","target_id")]
spec = "examples/streaming_daq/fpga_build_spec.yaml"
approved = hashlib.sha256(subprocess.check_output(["git","show",f"{head}:{spec}"])).hexdigest()
assert approved == "aec020deea2f5465ec070dd6ec2605b187523fb857ed69e74b2885575eccc2e3"
for case in ["approved_seed","wrong_device","missing_base","missing_candidate","wrong_target","wrong_sha","wrong_digest","failed_stale"]:
    with tempfile.TemporaryDirectory() as tmp:
        root = P(tmp)
        for sha,side in [(base,"base"),(head,"candidate")]:
            if case != "missing_"+side:
                shutil.copytree(P(".ci_fpga_artifacts")/target/sha,root/target/sha)
        if case.startswith("wrong"):
            path = root/target/head/"build_meta.json"
            data = json.loads(path.read_text())
            key,value = {"wrong_device":("device_part","LFE5U-45F-6BG381C"),"wrong_target":("target_id","other"),"wrong_sha":("git_commit_sha",base),"wrong_digest":("build_spec_sha256","a"*64)}[case]
            data[key] = value
            path.write_text(json.dumps(data))
        out = P("matrix_results")/case
        args = [sys.executable,"rtl_gate_estimator/scripts/ci_fpga_review.py","--mode","pr","--base-sha",base,"--head-sha",head,"--build-spec",spec,"--artifacts-root",tmp,"--out",str(out),"--enforce","--expected-candidate-build-spec-sha256",approved,"--base-producer-outcome","success","--head-producer-outcome","failure" if case=="failed_stale" else "success"]
        rc = subprocess.run(args).returncode
        result = json.loads((out/"review.json").read_text())
        verdict = result["decision"]["verdict"]
        print(case,rc,verdict,flush=True)
        if case == "wrong_device":
            assert (rc, verdict) == (2,"FAIL")
            assert any(c["code"]=="WRONG_DEVICE_TARGET" for c in result["checks"])
            continue
        assert (rc,verdict) == ((0,"PASS") if case=="approved_seed" else (3,"INCOMPLETE"))
