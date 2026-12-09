# Troubleshooting library installs: PyPI, wheels, source archives

## Where dependencies are declared

| Environment | Where you declare libraries | Notes |
|---|---|---|
| Serverless job task (python_wheel / spark_python / python_script) | job `environments[].spec.dependencies` + `environment_key` on the task | pip-style strings: `pkg==1.2`, `/Volumes/.../x.whl`, `../dist/*.whl`, `-r /Workspace/.../requirements.txt` |
| Serverless notebook | `%pip install` in the first cell, or the notebook's **Environment** side panel | `%pip` restarts Python, so put it first. Use `dbutils.library.restartPython()` after installing |
| Lakeflow Declarative Pipeline | pipeline `environment.dependencies` | Not the job's environments block. The pipeline `root_path` is on `sys.path`, so local packages under it import without installing. `%pip` is not supported in pipeline source files |
| Classic job cluster | task `libraries:` (`whl`, `pypi`, `requirements`, `maven`, `jar`) | Not available on serverless-only workspaces |
| Bundle-built local wheel | `artifacts:` block + reference `../dist/*.whl` | `bundle deploy` builds, uploads, and rewrites the path |

## Symptom → cause → fix

| Symptom | Likely cause | Fix |
|---|---|---|
| `ModuleNotFoundError: retail_etl` in the job | Task has no `environment_key`, or wheel not in dependencies | Add `environment_key: default`, and keep `../dist/*.whl` in the environment |
| Same error inside the pipeline | Pipeline has its own environment, and the package is outside `root_path` | Point `root_path` at the folder that contains the package (this repo uses `../src`), or add the wheel path to `pipelines.*.environment.dependencies` |
| `ERROR: ResolutionImpossible` / "conflicting dependencies" | Your pin clashes with a package preinstalled in the runtime / serverless environment version | Loosen the pin (`>=`), or match the version in the environment's release notes. Never pin `pyspark` / `delta-spark`. Use `pip install --dry-run` or `pipdeptree` locally to see the conflict |
| `AttributeError` / weird behaviour after install | A dependency silently upgraded or downgraded a runtime library (e.g. pandas, numpy) | Pin it explicitly to the runtime's version, or move to a newer `environment_version` |
| Wheel "is not a supported wheel on this platform" | Built for the wrong Python version or platform (`cp311-…-macosx`) | Build a pure-Python wheel (`py3-none-any`), or build on Linux with the runtime's Python version |
| Wheel deploys but the old code runs | Same version string, so pip treats it as already installed | Bump `version` in pyproject, or set the bundle preset `artifacts_dynamic_version: true` |
| `*.tar.gz` source archive fails to install | It must compile (C extensions), needs build tools, or setup.py fetches from the network | Prefer a prebuilt wheel. Otherwise build the wheel yourself and upload it to a UC Volume |
| `Could not find a version that satisfies…` | Package not on PyPI, a private index, or the workspace blocks egress | Upload the wheel to `/Volumes/<cat>/<schema>/<vol>/` and reference that path, or configure a private index |
| `bundle deploy`: "build failed" | `build` not installed locally / in CI | `pip install build` (or use `uv build`) |
| `PERMISSION_DENIED` reading a Volume wheel | Missing `READ VOLUME` grant | `GRANT READ VOLUME ON VOLUME … TO …` |
| Works in a notebook, fails in the job | The notebook `%pip` state is not shared with the job | Declare it in the job environment as well |

## Quick diagnostics
- Look at the job run's **Environment / Dependencies** log, or the task's driver log, for the pip output.
- On serverless: `%pip list` / `%pip show <pkg>` / `%pip freeze` in a notebook with the same `environment_version`.
- Locally: `pip install --dry-run -r requirements.txt` and `pipdeptree -r -p <pkg>`.
- Wheel contents: `unzip -l dist/*.whl`. Check that the package folder and the `entry_points.txt` are there.

## Failure scenarios to reproduce
1. Add `numpy==1.21.0` to the job environment, deploy, run, read the failure, then fix it.
2. Remove `environment_key` from the `etl` task. You get a ModuleNotFoundError. Fix it.
3. Change transforms.py without bumping the version, and deploy. See whether the change appears.
4. `pip download --no-binary :all: --no-deps tabulate` → upload the `.tar.gz` to a Volume → reference it as a dependency.
