# Hugging Face Spaces deployment

Create a Gradio Space on Hugging Face and copy its Git URL. The app expects the
Space's default branch to be `main`.

## One-time setup

The current provisional model is a binary `.joblib` file. Hugging Face rejects
raw binary Git blobs even when the file is below 10 MB, so the helper preserves
the Space's `.gitattributes` and tracks the model with Git LFS; the Hub stores
the LFS object through Xet.

Install and configure Git LFS and Git Xet in PowerShell:

```powershell
git lfs install
winget install git-xet
```

Restart the terminal after installation, then run:

```powershell
git xet install
```

Before the first push, create a Hugging Face access token with write access to
the Space. Check that Git Credential Manager is configured:

```powershell
git config --global --get credential.helper
```

If that prints nothing and Git for Windows includes Git Credential Manager, set
it with:

```powershell
git config --global credential.helper manager
```

Activate the environment that has the Hugging Face CLI installed, then log in
and save the token as a Git credential:

```powershell
hf auth login --add-to-git-credential
```

Paste the token at the prompt. Do not put it in the Space URL, script, README,
or repository. If Git continues using an old password, remove the saved
`huggingface.co` credential from Windows Credential Manager, repeat the login,
and retry.

From the project root, run the staging helper in PowerShell:

```powershell
.\scripts\deploy_space.ps1 -SpaceUrl https://huggingface.co/spaces/<username>/<space-name>
```

The helper clones the Space into a temporary directory, stages only the runtime
files and the 10 CSV files loaded by `data.py`, commits the staged snapshot,
adds the `space` remote, and pushes `main`. It retains existing Git attributes,
adds an LFS/Xet rule for `models/sport_model.joblib`, and checks that the model
is LFS-tracked before pushing:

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
