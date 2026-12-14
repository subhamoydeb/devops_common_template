# DevOps Common CI/CD Templates

Reusable Azure DevOps YAML step templates for Docker build/push, AKS deployment,
Mend, Veracode and Trivy scanning.

## Repository structure

```text
devops-templates/
├── build/
│   ├── docker-build-push.yml
│   └── set-image-tag.yml
├── deploy/
│   └── aks-deploy.yml
├── security/
│   ├── dotnet-mend-scan.yml
│   ├── nodejs-mend-scan.yml
│   ├── dotnet-veracode-scan.yml
│   └── trivy-scan.yml
├── common-pipeline.yml
├── dpm_id.json
├── project/
│   ├── ci-pipeline.yml
│   ├── cd-pipeline.yml
│   ├── README.md
│   └── manifests/
│       └── ExampleApi-deployment.yml
└── README.md
```

## Design

- `common-pipeline.yml` is the opt-in entry point.
- Each capability is an independent YAML steps template.
- Projects enable only the modules they need.
- Project-specific build/test/package/deploy steps stay in the consuming project's pipeline.
- Shared templates should change only when a reusable capability needs a deliberate, backward-compatible update.
- Docker image tagging is centralized in `build/set-image-tag.yml`.
- Docker tags use the source branch plus Azure Pipelines `BuildId`; they are immutable
  and suitable for traceable production deployments.

## Consume from an application repository

Replace `YourProject/devops-templates` with the actual Azure DevOps project/repository path.
The alias `devopsTemplates` is referenced by the template call.

```yaml
resources:
  repositories:
    - repository: devopsTemplates
      type: git
      name: YourProject/devops-templates
      ref: refs/heads/main

trigger:
  - main

pool:
  vmImage: windows-latest

steps:
  # Project-specific steps remain here.
  - task: PowerShell@2
    displayName: Project-specific pre-step
    inputs:
      targetType: inline
      script: |
        Write-Host "Application-specific preparation"

  # Enable only the common capabilities required by this application.
  - template: common-pipeline.yml@devopsTemplates
    parameters:
      enableDockerBuildPush: true
      enableAksDeploy: false
      enableDotnetMendScan: false
      enableNodejsMendScan: false
      enableDotnetVeracodeScan: false
      enableTrivyScan: true

      acrServiceConnection: my-acr-service-connection
      imageRepository: my-application
      dockerfilePath: $(Build.SourcesDirectory)/Dockerfile
      dockerBuildContext: $(Build.SourcesDirectory)

      trivyProjectKey: my-project-key
      trivyEnvironment: DEV
      trivyComponent: my-component
      acrName: myregistry.azurecr.io

  # Project-specific steps remain independent of this repository.
  - task: PowerShell@2
    displayName: Project-specific post-step
    inputs:
      targetType: inline
      script: |
        Write-Host "Application-specific completion"
```

## Enablement and configuration

| Module | Enable parameter | Main configuration |
|---|---|---|
| Docker build/push | `enableDockerBuildPush` | ACR connection, repository, Dockerfile, context |
| AKS deploy | `enableAksDeploy` | Kubernetes service connection, namespace, manifests |
| .NET Mend | `enableDotnetMendScan` | solution file, Mend config, .NET SDK, feed |
| Node.js Mend | `enableNodejsMendScan` | Node version, Mend config |
| .NET Veracode | `enableDotnetVeracodeScan` | solution, app profile, sandbox, feed |
| Trivy | `enableTrivyScan` | project key, environment, component, ACR/image |

## Secret variables

Create these as secret pipeline variables or link them from an approved variable group:

- `ADO_WS_APIKEY`
- `ADO_WS_USERKEY`
- `ADO_WS_WSS_URL`
- `QP_EXPRESS_KEY`

Do not put credentials in YAML parameters, source control, or application repository files.
For Trivy, allow the pipeline job to access `$(System.AccessToken)` and grant only the
permissions required by the installed QP Express task.

Veracode authentication is expected to be handled by the `SecurityProvider-VeraCode` service connection
shown in the supplied template.

## Important operational notes

1. These are **steps templates**. Include `common-pipeline.yml` under a job's `steps:`.
2. The common entry point runs enabled modules in this order: Docker build/push, .NET Mend,
   Node.js Mend, Veracode, Trivy, then AKS deployment.
3. The Docker image must exist before Trivy scans it. Enable Docker build/push before Trivy.
4. AKS deployment should run only after the image and manifests are ready. For production,
   consider a separate deployment stage with approvals and environment checks.
5. .NET Mend and Veracode templates currently perform their own restore/build work. If both
   are enabled, some build work may be repeated. A future optimization can separate build
   artifacts from scanner-only templates without changing application-specific pipelines.
6. The Node.js Mend template requires Node.js and an application `package-lock.json`.
7. Validate task versions and input names for `replacetokens@7`, `Veracode@3`, and
   `qpexpress-trivy@0` against the extensions installed in the target Azure DevOps organization.
8. Review the `dpm_id.json` placeholder and replace it with the organization's required
   schema and values before use.
9. Test in a non-production project before adopting it broadly.

## Change-management rule

Prefer adding a new optional module or parameter with a safe default rather than changing
existing behavior. Keep project-only logic in the application repository. Use pull requests,
versioned tags, and a migration note for breaking changes.


## Project folder: CI and CD

The `project/` folder is the project-specific consumer of the common templates.
Create two Azure DevOps pipeline definitions:

- **ExampleApi-CI** → `project/ci-pipeline.yml`
- **ExampleApi-CD** → `project/cd-pipeline.yml`

The CI pipeline builds and scans the application, pushes the image, and publishes
the Kubernetes manifest artifact. The CD pipeline consumes that artifact and routes
the deployment to DEV, QA or PROD based on the CI source branch. Configure environment
approvals in Azure DevOps rather than hardcoding approval logic in YAML.
