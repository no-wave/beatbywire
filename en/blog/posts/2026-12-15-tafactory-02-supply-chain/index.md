---
title: "Trusted Agent Factory ② From Commit to Signed Image: The Trusted Supply Chain and the Deployment Gate"
description: "An open-source build supply chain built with Konflux, Sigstore, Conforma, and Kyverno, followed through real logs"
date: 2026-12-15
categories: [trusted-agent-factory, supply-chain, sigstore, slsa, kyverno]
---

Part 1 introduced the goal of tying build evidence and runtime evidence to a single agent identity, along with the overall architecture. This post covers the first half of that path: from the moment a developer pushes a commit until that code becomes a signed image running on the cluster. Red Hat calls this stretch the Trusted Software Factory (TSF).

This stretch has to answer two questions. **Who built it, and with what?** And **does only an image that passes the checks get to run?** To answer them, this post follows the actual record of one sample agent image as it moved through the pipeline. The logs shown here are real output taken from the November 24, 2026 evidence package and the cluster backup.

<table>
<colgroup>
<col style="width: 25%" />
<col style="width: 25%" />
<col style="width: 25%" />
<col style="width: 25%" />
</colgroup>
<tbody>
<tr>
<td style="text-align: center;"><p><strong>3 min 47 s</strong></p>
<p><strong>push → signed image</strong></p>
<p>PipelineRun start to finish</p></td>
<td style="text-align: center;"><p><strong>31 / 0</strong></p>
<p><strong>Conforma passes / violations</strong></p>
<p>SLSA-based policy taf-slsa3</p></td>
<td style="text-align: center;"><p><strong>8 types</strong></p>
<p><strong>Open-source security checks</strong></p>
<p>0 failures · 1 warning</p></td>
<td style="text-align: center;"><p><strong>12 / 12</strong></p>
<p><strong>Deployment gate scenarios</strong></p>
<p>4 allowed · 8 denied, as expected</p></td>
</tr>
</tbody>
</table>

Based on the build of the sample agent image `agent-on-push-tdj5g`

## 01 Source: One GitHub Repository, a Mirror Inside the Cluster

The repository developers see is a single one on GitHub. Inside the cluster there is a Forgejo instance that receives the GitHub repository as a pull mirror. Pipelines-as-Code starts the build from the Forgejo side.

The reason for this split is air-gapped environments. Even if development happens on GitHub, a real institutional environment cannot depend on an external repository for builds. If the build trigger sits on a Git server inside the cluster from the start, moving to an air-gapped network only requires replacing GitHub with the internal Forgejo.

The policy checks the source first as well. Conforma's default rule only checks whether the requested source and the source in the provenance match. On top of that, we added a custom rule, `taf_source_repository`, which checks against an allow list whether the repository the provenance points to is **a repository that may be built in the first place**. This prevents an image built from an arbitrary repository from arriving with a perfectly normal provenance.

## 02 Build and Scanning: Replacing Commercial Tasks with Open Source

Konflux handles the build. Konflux is a platform that ties together build, test, and release on top of Tekton, and it runs a fixed pipeline for each commit. The sample agent's build was triggered by a push event and finished in 3 minutes 47 seconds.

Konflux's default pipeline includes tasks that rely on commercial services. We replaced all of them with open-source tools.

| Check | Tool | What it does |
|---|---|---|
| CVE (image) | Clair v4.9, Trivy v0.76 | Known vulnerabilities in image packages |
| SAST | OpenGrep v2.0 | Static analysis of source (custom rules) |
| Malware | ClamAV | Malware scan of image files |
| Other | Konflux default tasks | Shell and Unicode SAST, RPM signature check, outdated base image check |

Below are the scan results taken verbatim from the evidence package. There are 0 "fixable" vulnerabilities; the "unfixable" ones are base image vulnerabilities for which the distribution has not yet released a patch. `deprecated-base-image-check` raised 1 warning.

![Raw results of the 8 security checks in the build pipeline](media/log-scans.png)

We do not claim that every check is a substantive pass. `rpms-signature-scan` has 0 passes, because the OS packages in this image are deb rather than RPM, so there was nothing to check. The evidence package records the numbers exactly as they are and leaves the interpretation to the reader.

The build produces an SPDX-format SBOM (92 packages), which is uploaded automatically to Trustify, the SBOM repository.

## 03 Signing: Keyless Signing and a Self-Hosted Transparency Log

Once the image is built, Tekton Chains signs two things. One is the image itself, and the other is the SLSA provenance, which records which source and which pipeline produced the image.

The signing is Sigstore-style **keyless signing**. Each time something is signed, Fulcio verifies the identity of the workload's Kubernetes service account and issues a short-lived certificate. With no long-lived signing key, there is less to worry about in terms of key leakage. Instead, "who signed when" is recorded in Rekor, the transparency log. Later, anyone can use the Rekor entry to confirm that the signature really existed at that time.

Rather than using the public Sigstore, we ran Fulcio, Rekor, and TUF inside the cluster ourselves. Internal build records of an institution cannot be posted to a public transparency log, and the same structure has to work in an air-gapped network.

![Build evidence summary: source, automated build, image signature, provenance, SBOM, policy check](media/build.png)

For the sample agent image, three records were left in Rekor.

| Record | Signer | Rekor |
|---|---|---|
| Image signature | Tekton Chains service account | #227 |
| SLSA provenance | Tekton Chains service account | #229 |
| Conforma pass attestation | Integration test service account | #230 |

## 04 Policy Verdict: Conforma and the Pass Attestation

A signature does not mean the image is good. A signature only shows "who made it." So once the build finishes, Konflux's integration test evaluates the image with Conforma (formerly Enterprise Contract).

Conforma is a set of policies written in Rego that checks the image's signature, provenance, build task configuration, and scan results. We started from the `slsa3` policy provided by Red Hat and added the source repository rule described above to create the `taf-slsa3` policy. The sample agent image passed 31 checks, with 0 warnings and 0 violations.

![Raw Conforma policy check results and Rekor entries](media/log-conforma.png)

Here we added one more step. **Only when Conforma finishes with zero violations**, the result is attached to the image as an attestation (`https://taf.local/attestation/conforma/v1`) and signed keylessly. If the Conforma result existed only in the pipeline log, there would be no way to verify it at deployment time. With a signed pass attestation attached to the image, the deployment gate can inspect that attestation directly.

## 05 Deployment Gate: An Image Without a Pass Attestation Does Not Run

Kyverno acts as the gate. We created a policy named `taf-images` using Kyverno v1.20's `ImageValidatingPolicy`, and in namespaces that use TSF images, only images that have all three of the following are allowed:

1. A Tekton Chains signature made with a certificate issued by the self-hosted Fulcio
2. An SLSA provenance attestation
3. A Conforma pass attestation

In the `agents` namespace, where agents run, we added one more policy. `agents-images` allows nothing except TSF images and designated sidecar images. Both policies are set to Deny. If the conditions are not met, the pod is never created.

We confirmed that the gate actually works with a demo script. It sends dry-run pod creation requests to the Kubernetes API server and tests, one by one, what should be allowed and what should be denied.

| Expected | Scenario |
|---|---|
| Allow | TSF image with signature, provenance, and Conforma pass all present |
| Allow | TSF image in `agents` |
| Allow | Evidence collector image |
| Allow | Namespace outside the gate's scope |
| Deny | Image without a Conforma attestation |
| Deny | Artifact without a Chains signature |
| Deny | Image referenced by tag rather than digest |
| Deny | External image (nginx) in `agents` |
| Deny | Attaching an external image with `kubectl debug` |
| Deny | Attaching an unsigned artifact with `kubectl debug` |
| Deny | Image without Conforma in the evidence namespace |
| Deny | Tag-referenced image in the evidence namespace |

There is a reason `kubectl debug` is listed separately. If only pod creation were blocked, the gate could be bypassed by attaching an ephemeral container to an already running pod. So we included `pods/ephemeralcontainers` among the policy targets. All twelve scenarios were judged as expected.

Passing the gate is also verified after the fact. Kyverno periodically rescans running pods and leaves a PolicyReport. Below is the original PolicyReport for the sample agent pod. Both policies show `pass`.

![Kyverno PolicyReport: gate verdict for the running agent pod](media/log-kyverno.png)

Finally, the evidence collector compares, by digest, **whether the image that was built and the image actually running are the same**. However good the build evidence is, it means nothing if what is running is a different image.

![The digests of the built image and the running image match, and both gate policies pass](media/gate.png)

## 06 Limitations, Stated Honestly

These are the things this stretch did not verify, or deliberately does not claim.

- **We do not claim SLSA L3 isolation.** It is a single node, so the build pods and the signing components run on the same node. We restricted connections into the signing components and the secret store (OpenBao) per caller with NetworkPolicy, and confirmed that 32 cases were blocked as expected. Even so, this is not node-level isolation.
- **The signer identity alone is not enough in some respects.** The integration test service account that signs the Conforma result can also be used by other pipelines in the same namespace. The signer identity alone cannot prove that "the Conforma task made this."
- **The pass attestation reflects the policy at that point in time.** Even if the policy changes, attestations that have already been attached are not rechecked.
- **There is no post-deployment vulnerability management.** There are only scan results from build time, and no record tracking vulnerabilities newly disclosed after deployment.
- **SBOM fields are not fully populated.** Not all NTIA minimum elements are filled in, and the image supplier name is recorded as the upstream name rather than the actual producer.

In the end, the build supply chain guarantees only that "only trustworthy images run." But for an AI agent, the real risk begins after it is running. Even a trustworthy image cannot tell us in advance what it will call during operation. The next post covers how we controlled and recorded the model and tool calls of running agents, and how we bundled all the evidence into a single signed package.

**Series contents**

1. [From Build to Runtime: Tying Everything to a Single Agent Identity](../2026-12-14-tafactory-01-overview/index.html)
2. From Commit to Signed Image: The Trusted Supply Chain and the Deployment Gate (this post)
3. [What Was Called and What Was Blocked: Runtime Controls and the Evidence Package](../2026-12-16-tafactory-03-runtime-evidence/index.html)
