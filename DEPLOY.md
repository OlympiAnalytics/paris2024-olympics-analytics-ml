# Hugging Face Spaces deployment

Create a Gradio Space on Hugging Face and copy its Git URL. The app expects the
Space's default branch to be `main`.

From the project root, run the staging helper in PowerShell:

```powershell
.\scripts\deploy_space.ps1 -SpaceUrl https://huggingface.co/spaces/<username>/<space-name>
```

The helper clones the Space into a temporary directory, stages only the runtime
files and the 10 CSV files loaded by `data.py`, commits the staged snapshot,
adds the `space` remote, and pushes `main`:

```text
git remote add space https://huggingface.co/spaces/<username>/<space-name>
git push --set-upstream space main
```

The helper performs those Git operations in its temporary staging clone; it does
not push from or change the GitHub project repository. The Space receives neither
`data/results/` nor the unused source CSVs, tests, notebooks, or training code.
The temporary directory is removed after the push attempt.

If W&B monitoring is enabled, set `WANDB_API_KEY` as a Space secret under
**Settings → Variables and secrets → Secrets**. Do not add the key to a file or
commit it. W&B and the ML tab remain provisional and should be finalized by the
teammate before production use.
