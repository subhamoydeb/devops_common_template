# Example Service API project pipelines

This folder contains the project-specific CI and CD entry points. Shared reusable
steps remain in the repository-root `build/`, `security/`, `deploy/` and
`common-pipeline.yml` files.

## Files

- `ci-pipeline.yml` — branch/path-triggered build, Docker build/push, Mend, Veracode,
  Trivy and manifest artifact publication.
- `cd-pipeline.yml` — consumes the CI `manifests` artifact and deploys to DEV, QA
  or PROD according to the source branch.
- `manifests/ExampleApi-deployment.yml` — Kubernetes Deployment and ClusterIP Service.

## Azure DevOps setup

1. Create a pipeline named **ExampleApi-CI** from `project/ci-pipeline.yml`.
2. Create a second pipeline from `project/cd-pipeline.yml`.
3. In the CD pipeline, confirm the pipeline resource `source: ExampleApi-CI` matches
   the exact CI pipeline name.
4. Create variable groups shown in `ci-pipeline.yml` and `cd-pipeline.yml`, and
   authorize the pipelines to use them.
5. Set `aksServiceConnection` and `aksNamespace` in each environment-specific
   `pipeline-config-data-*` variable group.
6. Configure Azure DevOps Environments `exampleapi-dev`, `exampleapi-qa` and
   `exampleapi-prod`; add approvals/checks to QA and PROD as required.
7. Verify the ACR service connection variable `acrServiceConnection`, registry
   variable `acrname`, Mend configuration file path, Veracode service connection,
   Trivy project key and all extension task versions.

## Separation of responsibilities

- Common template changes belong in the repository root and should be backward-compatible.
- Project-only steps and application-specific paths/values belong in this folder.
- Environment credentials and endpoints belong in protected variable groups/service connections.
- Do not add secret values to YAML or commit them to source control.

## Important validation before first run

The variable group image supplied shows group names, not their internal variable names.
This example expects `aksServiceConnection`, `aksNamespace`, `acrServiceConnection`,
`acrname`, and `Exampleapi_projectKey`; map these names to your actual Library
variables if they differ.

The example pipeline is configured for a .NET 8 solution, Mend config, Veracode profile
`Example 2.0`, Trivy component `ExampleServiceAPI-Api`, and feed ID
`b94c288d-0e4f-4ceb-862b-b5db3554d9f6`. Confirm these values with the project owner
before enabling production deployment.
