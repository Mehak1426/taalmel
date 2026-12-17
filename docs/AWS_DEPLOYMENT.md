# AWS deployment (owner: Diksha)

**Recommended approach (the one this repo is built for):** AWS SAM with one Lambda container image used by two functions (API + worker), an HTTP API, a private S3 bucket, one DynamoDB table and Bedrock. The frontend goes on Amplify Hosting.
*Why:* it is pay-per-use, has nothing always-on, and is the stack the team plan agreed on. SAM is also listed by the organisers as an AWS open-source tool.

Nothing in this repository deploys by itself. Every chargeable resource is created only when **you** run `sam deploy` and type `y`.

All commands are PowerShell from the repository root unless stated otherwise. Replace `taalmel` (profile), `ap-south-1` (region) and the IDs with your own values.

---

## 1. Account prerequisites (once, ~20 min)
1. **Root user:** sign in to the AWS console as root, then **IAM > Security credentials > Assign MFA**. Never use root for daily work, and never share its password.
2. **Users for the team:** IAM > Users > Create user, one per person.
   - Diksha (deployer): console access, plus the policies **PowerUserAccess** and **IAMFullAccess** (SAM must create roles for the Lambda functions). This is broad, so use it only in this hackathon account, with MFA.
   - Bhavagna and Mehak: **ReadOnlyAccess** (enough to see logs, S3 objects and DynamoDB items for the demo). Add more only if needed.
   - Turn on MFA for every user.
3. **Access keys for the CLI** (Diksha only, unless others deploy): the user > Security credentials > **Create access key** > "Command Line Interface". Save it in a password manager. **Never** put keys in the repo, in `.env` files, in screenshots or in chat.
4. **Budgets:** Billing > Budgets > Create budget > *Cost budget*. Create three: $10, $25 and $50 monthly, each with an email alert at 100% to all three of you. **Budget alerts are emails, not spending caps:** AWS does not stop resources when a budget is exceeded.
5. **Credits:** new AWS accounts get up to $200 in credits (per the hackathon page). If you need more, use the organisers' official credits request form (linked on the hackathon page). Don't use any other channel.

## 2. Install and verify the tools
| Tool | Check | Install |
|---|---|---|
| AWS CLI v2 | `aws --version` | https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html |
| SAM CLI | `sam --version` | https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html |
| Docker Desktop | `docker info` (must print a Server section) | https://www.docker.com/products/docker-desktop/ |
| cfn-lint | `cfn-lint --version` | `pip install cfn-lint==1.40.0` (in the venv) |

Docker must be **running** (whale icon in the system tray) before `sam build`. The first build downloads the Lambda base image (about 600 MB) and builds an image of roughly 1.5-2 GB. Have **6+ GB free**.

## 3. CLI profile and credentials
```powershell
aws configure --profile taalmel
# AWS Access Key ID: <paste>   Secret: <paste>   Default region: ap-south-1   Output: json
aws sts get-caller-identity --profile taalmel
```
Success: JSON with your `Account` and `Arn` (user/diksha...). Failure `InvalidClientTokenId`: the key is wrong or inactive.

## 4. Choose the region
Use **one region** for everything. Pick the region where your chosen Bedrock model works for you (Section 5); `ap-south-1` (Mumbai) is closest to you. Check: `aws configure get region --profile taalmel`.

## 5. Bedrock: availability, access and one real test (before enabling it)
1. Console > **Amazon Bedrock** (in your region) > **Model catalog**. Choose a small, inexpensive text model that supports the Converse API and can write Hindi, for example a "Lite"/"Haiku"-class model. Copy its **exact model ID**.
   - Some models in some regions can only be called through a **cross-region inference profile**. Its ID has a prefix such as `apac.` or `us.`. If the catalog or **Cross-region inference** page shows one, copy that ID instead.
   - Some providers ask for a one-time **access request or use-case form**. Complete it if prompted.
2. Run the real smoke test (costs a fraction of a cent):
```powershell
pip install boto3
python scripts\bedrock_smoke_test.py --region ap-south-1 --model-id <MODEL_OR_PROFILE_ID> --profile taalmel
```
Success: `SUCCESS - Bedrock answered:` followed by a Hindi sentence. On failure, the script explains the error code (AccessDenied, Validation = wrong ID, ResourceNotFound = not in this region).
3. Until this passes, keep `CoachProvider=template`. The app works fully with the English/Hindi templates and labels them honestly.

## 6. Validate and build
```powershell
cd infra
cfn-lint template.yaml
sam validate --lint --profile taalmel
sam build
```
Success: `Build Succeeded`. The first build takes 5-15 minutes and later builds reuse the cache.
`sam build` builds the image from `backend/Dockerfile`, using the **repository root** as the Docker context (`DockerContext: ..`). It runs `pip install` *inside* the Lambda base image (Linux, Python 3.12, x86_64), so your Windows Python doesn't matter.

## 7. Deploy (first time)
```powershell
Copy-Item samconfig.example.toml samconfig.toml     # edit region/profile inside if needed
sam deploy --guided --profile taalmel
```
Answers: stack name `taalmel`; region e.g. `ap-south-1`; `AllowedOrigins` = `http://localhost:5173`; `CoachProvider` = `template`; `BedrockModelId` = empty; MaxVideoMB `50`; AnalysisImpl `real`; *Confirm changes before deploy* **Y**; *Allow SAM CLI IAM role creation* **Y**; *ApiFunction has no authentication. Is this okay?* **y** (the app uses session tokens checked in code); *Save arguments to configuration file* **Y**.
SAM shows the change set (S3 bucket, DynamoDB table, two Lambda functions, HTTP API, roles, log groups). Type **y**.
Success: `Successfully created/updated stack - taalmel` and an **Outputs** table. Copy **ApiUrl**.

## 8. Verify every resource
```powershell
$api = "https://<id>.execute-api.ap-south-1.amazonaws.com"
Invoke-RestMethod "$api/v1/health"                       # status ok, mode aws
python ..\scripts\smoke_test_api.py --base-url $api      # first job can take ~60 s (cold start)
```
- **S3:** Console > S3 > the bucket from Outputs > `sessions/` contains uploads and results. *Permissions*: "Block all public access: On".
- **DynamoDB:** Console > DynamoDB > Tables > the table > **Explore items**: SESSION#... items with `JOB#...` records, `status = completed`.
- **Lambda:** Console > Lambda > the two functions. Worker: timeout 5 min, async retries 0.
- **CloudWatch logs:** `sam logs --stack-name taalmel --name WorkerFunction --profile taalmel --tail`
  Log lines show routes and job ids only, never pose data, tokens or signed URLs.

## 9. Turn on Bedrock (after Section 5 passed)
```powershell
cd infra
sam deploy --profile taalmel --parameter-overrides "AllowedOrigins=http://localhost:5173" CoachProvider=bedrock "BedrockModelId=<MODEL_OR_PROFILE_ID>"
```
Check: run the smoke test. `coach (hi)` should show `source=bedrock`. If it still shows `template`, the `fallback_reason` says why (for example `bedrock_access_denied` or `bedrock_model_not_found`).

## 10. Amplify Hosting (frontend)
1. Console > **AWS Amplify** > **Create new app** > **GitHub** > authorize > repository `taalmel`, branch `main`.
2. Tick **My app is a monorepo** and enter app root `frontend`. Amplify reads `amplify.yml` from the repository root.
3. **Advanced settings > Environment variables:** `VITE_API_MODE` = `api`, `VITE_API_BASE_URL` = your ApiUrl (no trailing slash).
4. **Save and deploy.** Success: a green "Deployed" status and a URL like `https://main.d1abc2def3.amplifyapp.com`.
Every push to `main` redeploys automatically.

## 11. Connect frontend and backend (CORS)
The API and the S3 bucket only accept browsers from the origins you list:
```powershell
cd infra
sam deploy --profile taalmel --parameter-overrides "AllowedOrigins=http://localhost:5173,https://main.d1abc2def3.amplifyapp.com" CoachProvider=bedrock "BedrockModelId=<ID>"
```
(Keep your current CoachProvider/BedrockModelId values.) Then open the Amplify URL, try a sample, and in DevTools (F12) > Console check for **no CORS errors**.

## 12. Redeploy after code changes
```powershell
git pull
cd infra
sam build
sam deploy --profile taalmel
```
(`samconfig.toml` remembers your parameters.) The frontend redeploys on every push to `main`.

## 13. Rollback
- A failed `sam deploy` rolls back automatically: CloudFormation restores the previous working stack.
- To go back to older code: `git checkout <older-commit>`, then `sam build`, then `sam deploy`, then `git checkout main`.
- To stop all processing immediately: Console > Lambda > ApiFunction > Configuration > Concurrency > **Reserve 0**.

## 14. Cleanup (after judging is finished)
```powershell
$bucket = "<BucketName output>"
aws s3 rm "s3://$bucket" --recursive --profile taalmel
sam delete --stack-name taalmel --profile taalmel
```
`sam delete` also offers to delete the ECR image repository it created. Answer **y**. Then delete the Amplify app (Amplify > App settings > General > Delete app) and check **Billing > Bills** a day later. Uploaded files expire after 3 days anyway.

## Fallback (only if container images are impossible for you)
If Docker cannot run on any team laptop, you can still deploy the image from a **GitHub Actions** runner (Linux, Docker preinstalled) with short-lived credentials. That is more setup, so ask the team before choosing it. A zip-based Lambda deployment is **not** recommended here: librosa + numba + scipy exceed the 250 MB zip limit.
