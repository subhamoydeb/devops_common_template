# Common DevOps CI/CD Templates

Reusable Azure DevOps YAML templates for building and publishing container
images, running security scans, and deploying applications to Azure Kubernetes
Service (AKS). This README explains the architecture and how to adopt the
templates for a new application.

## What this repository provides

The templates are optional building blocks, not a complete application build.
An application pipeline remains responsible for its own unit tests, application
configuration, and any language- or framework-specific steps that are not
provided here.

| Capability | Template | Purpose |
|---|---|---|
| CI orchestration | `devops-templates/common-pipeline.yml` | Enables selected shared steps in a defined order |
| Docker image | `devops-templates/build/docker-build-push.yml` | Generates a unique tag, then builds and pushes an image to ACR |
| Image tag | `devops-templates/build/set-image-tag.yml` | Creates a normalized `<branch>-<BuildId>` tag |
| AKS deployment | `devops-templates/deploy/aks-deploy.yml` | Replaces manifest tokens and deploys to a Kubernetes namespace |
| Mend for .NET | `devops-templates/security/dotnet-mend-scan.yml` | Restores, builds, and scans a .NET solution |
| Mend for Node.js | `devops-templates/security/nodejs-mend-scan.yml` | Installs locked dependencies and scans a Node.js project |
| Veracode for .NET | `devops-templates/security/dotnet-veracode-scan.yml` | Publishes .NET binaries and runs a Veracode scan |
| Trivy / QP Express | `devops-templates/security/trivy-scan.yml` | Scans the tagged image in ACR |

All modules are disabled by default. Enable only the capabilities the
application needs. Templates are **steps templates** and must be included
inside a job's `steps:` list.

## Architecture

```mermaid
flowchart LR
    Dev[Application repository<br/>commit or pull request] --> CI[Azure DevOps CI pipeline]
    Shared[Common template repository] --> CI
    CI --> Tests[Application-specific<br/>build and tests]
    Tests --> Docker[Build image<br/>generate branch-BuildId tag]
    Docker --> ACR[(Azure Container Registry)]
    Docker --> Mend[Optional Mend scans]
    Docker --> Vera[Optional Veracode scan]
    ACR --> Trivy[Optional Trivy image scan]
    Docker --> Manifest[Render image into<br/>Kubernetes manifest]
    Manifest --> Artifact[(Pipeline artifact<br/>manifests)]
    Artifact --> CD[Azure DevOps CD pipeline]
    Shared --> CD
    CD --> Gate{Environment approvals<br/>and checks}
    Gate --> DevAKS[DEV AKS namespace]
    Gate --> QaAKS[QA AKS namespace]
    Gate --> ProdAKS[PROD AKS namespace]
```

### CI and CD flow

1. A change to the application repository starts CI according to that
   pipeline's branch and path triggers.
2. The application pipeline runs application-specific checks, then calls the
   shared template orchestrator for the selected modules.
3. If enabled, Docker build/push generates a tag from the normalized source
   branch and Azure Pipelines `Build.BuildId`, then pushes the image to ACR.
   The build ID makes the tag unique to a pipeline run.
4. Enabled Mend, Veracode, and Trivy modules run. Trivy uses the generated
   image tag, so Docker build/push must be enabled when Trivy is enabled.
5. For Kubernetes delivery, CI prepares a deployment manifest with the image
   registry, repository, and tag, then publishes it as a pipeline artifact.
6. CD downloads that artifact and deploys it to the environment selected by
   the source branch. Azure DevOps Environment approvals and checks control
   promotion; keep approval policy in Azure DevOps, not in application YAML.

The supplied project example uses separate CI and CD pipeline definitions.
This keeps deployment credentials and environment configuration separate from
the image build. Applications that do not deploy to AKS can omit the CD
pipeline and deployment module.

## Repository layout

```text
devops-templates-common-project/
├── README.md
└── devops-templates/
    ├── common-pipeline.yml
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
    └── project/
        ├── ci-pipeline.yml
        ├── cd-pipeline.yml
        └── manifests/
            └── ExampleApi-deployment.yml
```

The `project/` directory is an Example Service API consumer and a starting
reference, not a generic application. Replace its names, paths, branch rules,
manifests, variable groups, and service connections before using it. This
README is the repository's single source of setup and architecture guidance.

## Onboard a new application

### 1. Prepare the application repository

Confirm the application has the files needed by its selected modules:

- Docker: a working `Dockerfile` and build context.
- .NET Mend or Veracode: a solution file and access to required NuGet feeds.
- Node.js Mend: `package.json`, `package-lock.json`, and a Mend configuration
  file. The template uses `npm ci`, so a committed lock file is required.
- AKS: Kubernetes deployment manifests with the expected token placeholders.
- Trivy: an ACR image built and pushed in the same run with the shared image
  tag.

Add application-specific compile, test, and packaging steps to the application
pipeline. Keep application paths, names, and non-secret settings with the
application; keep reusable build, scan, and deployment logic in this repository.

### 2. Add the common template repository

In the application pipeline, declare the common-template repository as a
resource. Update the Azure DevOps project/repository name and choose the
appropriate branch or release tag:

```yaml
resources:
  repositories:
    - repository: commonTemplates
      type: git
      name: <Azure-DevOps-Project>/<Common-Templates-Repository>
      ref: refs/tags/v1.0.0
```

The alias (`commonTemplates`) is used in template references. If the
application pipeline is stored in this same repository instead, use the
relative template path without the `@commonTemplates` suffix.
Use a tag that has actually been published by the template repository; the
`v1.0.0` value above is an example release reference.

### 3. Call the shared CI steps

Put application tests before the shared-template call when they should prevent
image creation on failure. Select modules and supply their configuration:

```yaml
steps:
  # Add application-specific restore, build, and test steps here.

  - template: devops-templates/common-pipeline.yml@commonTemplates
    parameters:
      enableDockerBuildPush: true
      enableAksDeploy: false
      enableDotnetMendScan: false
      enableNodejsMendScan: false
      enableDotnetVeracodeScan: false
      enableTrivyScan: false

      acrServiceConnection: $(acrServiceConnection)
      imageRepository: my-team/my-application
      dockerfilePath: $(Build.SourcesDirectory)/src/MyApplication/Dockerfile
      dockerBuildContext: $(Build.SourcesDirectory)/src/MyApplication

  # Add any application-specific post-build steps here.
```

Replace sample values and enable the required scans. `acrServiceConnection`
must name an Azure DevOps Docker registry service connection. The image
repository and Docker paths must match the application and ACR configuration.
For other supported parameters, consult the parameter declarations in
[`common-pipeline.yml`](devops-templates/common-pipeline.yml).

### 4. Set up CI manifest publication (AKS applications)

For applications using the supplied CI/CD pattern:

1. Keep a Kubernetes manifest in the application repository. The example
   manifest uses `{{containerregistryurl}}` and `{{tagname}}` for the image;
   CI replaces these before publication.
2. Prepare the rendered manifest after the image has been pushed, and publish
   it as a pipeline artifact named `manifests`. The example implementation is
   in [`ci-pipeline.yml`](devops-templates/project/ci-pipeline.yml).
3. In CD, declare the CI pipeline as a pipeline resource, download its
   `manifests` artifact, and call
   [`aks-deploy.yml`](devops-templates/deploy/aks-deploy.yml).
4. Define any remaining manifest tokens (for example replica count, node pool,
   or Key Vault endpoint) in the appropriate protected environment variable
   group. The deployment template fails if required token values are missing.
5. Set the Kubernetes service connection and namespace per environment.
   Configure DEV, QA, and PROD Azure DevOps Environments and attach approvals
   or checks according to organizational policy.

The example CD uses separate branch-conditioned stages for DEV, QA, and PROD.
Adjust the source branch names and mapping to the application's release
strategy. Confirm that the CD pipeline's `source` exactly matches the
registered CI pipeline name.

### 5. Configure secure pipeline resources

Create and authorize only the resources required by enabled modules:

- **Variable groups:** store non-secret environment configuration and secret
  variables in Azure DevOps Library; authorize the relevant pipelines.
- **ACR service connection:** required for Docker build/push and image login.
- **AKS/Kubernetes service connection:** required for deployment, scoped to the
  intended cluster and namespace.
- **Mend secrets:** `ADO_WS_APIKEY`, `ADO_WS_USERKEY`, `ADO_WS_WSS_URL`.
- **Trivy secret:** `QP_EXPRESS_KEY`; allow access to `$(System.AccessToken)`
  and grant the QP Express task only the required permissions.
- **Veracode service connection:** the supplied template expects a connection
  named `SecurityProvider-VeraCode`; verify that it exists in the organization.

Never put credentials in YAML, template parameters, manifests, or source
control. Use secret variables, approved variable groups, and service
connections. The sample names in the project pipeline are examples; map them
to the organization's actual resource names.

### 6. Configure triggers, environments, and validation

- Set CI branch and path triggers to the application repository's strategy.
- Set CD pipeline-resource triggers and stage conditions to the same branches.
- Create Azure DevOps Environments for deployment targets and configure
  approvals/checks outside YAML. Configure an exclusive lock on production;
  the example CD stage uses sequential lock behavior to avoid racing deploys.
- Confirm installed Azure DevOps task/extension versions and permissions.
  The templates use tasks including `Docker@2`, `KubernetesManifest@1`,
  `replacetokens@7`, `Veracode@3`, and `qpexpress-trivy@0`.
- Verify paths, variable-group names, feed IDs, scanner configuration, ACR
  image naming, and all manifest tokens before the first run.
- Run the pipeline in a non-production environment first; verify the image
  tag, scan results, published artifact, and deployed workload before
  enabling production.

### Automated template validation

`devops-templates/validation/azure-pipelines-validation.yml` checks YAML
syntax, JSON syntax, and local template references. Register it as an Azure
DevOps pipeline and require it as a branch-policy build validation for pull
requests in Azure Repos. Its PR trigger can also be used with providers that
support YAML PR triggers. This validates file structure and references; Azure
DevOps still performs the authoritative template compilation when a consumer
pipeline runs.

The example CI pipeline runs the application's .NET tests before the shared
template can build or push the image. Ensure the solution includes the intended
test projects and that test results are published; add equivalent test steps
for applications using other stacks. Veracode is configured to fail on policy
failure. Configure the Mend policy in its configuration file and confirm the
agent exits non-zero for blocking findings. Also confirm the installed QP
Express/Trivy task is configured to fail the pipeline for findings that your
organization treats as blocking before relying on it as a release gate.

## Supplied Example Service API pipelines

The `devops-templates/project/` directory contains example entry points:

- `ci-pipeline.yml` — branch/path-triggered CI with Docker image publishing,
  Mend, Veracode, Trivy, and manifest artifact publication.
- `cd-pipeline.yml` — downloads the CI `manifests` artifact and deploys to
  DEV, QA, or PROD based on the CI source branch.
- `manifests/ExampleApi-deployment.yml` — example Kubernetes Deployment and
  ClusterIP Service.

The example assumes Azure DevOps pipelines named **ExampleApi-CI** and
**ExampleApi-CD**. The CD pipeline resource's `source` must exactly match the
CI pipeline's configured name. Create the Azure DevOps Environments
`exampleapi-dev`, `exampleapi-qa`, and `exampleapi-prod`; configure approvals
and checks on the environments, especially QA and PROD.

The sample uses variable groups including `Common_Variable_Group`,
`pipeline-config-data-dev`, `pipeline-config-data-qa`, and
`pipeline-config-data-prod`. It expects variables such as
`aksServiceConnection`, `aksNamespace`, `acrServiceConnection`, `acrname`, and
`Exampleapi_projectKey`; map these to the names in your own Azure DevOps
Library. Confirm the example's .NET version, Mend configuration path,
Veracode profile, Trivy component, NuGet feed, ACR values, and branch names
with the application owner before use. These are sample-specific settings,
not defaults for a new application.

The `dpm_id.json` file contains illustrative dummy data and is not consumed by
the shared YAML templates. Its schema is not defined in this repository. Do
not use the dummy value in a real environment; the owning team must replace it
with the organization's approved schema and value, or confirm that the file
is unnecessary and remove it.

## Module dependencies and order

`common-pipeline.yml` runs enabled modules in this order:

1. Docker build and push
2. .NET Mend
3. Node.js Mend
4. Veracode
5. Trivy
6. AKS deployment

The shared pipeline does not enforce that a particular scanner is enabled or
that a deployment is appropriate for the current branch; configure flags,
conditions, and Azure DevOps environment checks deliberately. Trivy requires
the image to have been built and pushed. For production, a separate CD pipeline
is recommended so deployment can use approvals and environment-specific
credentials.

The .NET Mend and Veracode templates each perform restore/build work. Enabling
both may repeat that work. The .NET examples use .NET 10 defaults; explicitly
set the SDK version supported by the application. Review scanner and build
outputs to confirm they match the application's policy.

The Node.js Mend module requires Node.js, an application `package.json`, a
Mend configuration file, and `package-lock.json`; it uses `npm ci` to install
locked dependencies. Check that the task versions and input names for
`replacetokens@7`, `Veracode@3`, and `qpexpress-trivy@0` are available in the
target Azure DevOps organization.

## Making changes to shared templates

Keep application-only logic in the consuming repository. When extending these
templates, prefer an optional parameter with a safe default, preserve existing
consumer behavior, and document any migration needed for incompatible
changes. Use a pull request and validate at least one consumer pipeline before
rolling a shared-template change out broadly.

Publish compatible changes using semantic version tags (`vMAJOR.MINOR.PATCH`).
Consumers should pin to a tested tag and upgrade deliberately; reserve major
versions for breaking changes. The template maintainers own compatibility,
release notes, and validation-pipeline health. Application owners own their
tests, environment values, service connections, and deployment approvals.
