# Lab 5 · Verify the delivery and prepare the form

## 1. Check the revision and evidence

1. Start at the [public repository](https://github.com/starkgit91/edgecommit-asic). Use **Actions → gds** and select the exact build. In the summary, confirm that **gds**, **precheck** and **gl_test** passed on that run. The optional viewer is unrelated to acceptance.
2. Download **tt_submission**, **precheck_reports** and **gatelevel_test_results**. Check the full revision from `tt_submission/commit_id.json`. The commit publishing a copy of the results can be newer than the revision that produced the chip. Use the build revision in the entry.
3. Download the matching **GDS_logs** and look up the resolved settings, versions, timing, LVS and power evidence from Lab 3. Save all files before the GitHub retention period expires.
4. Return to the repository root. Compare your downloaded files with the archived reference. In the following commands `S` must refer to the **extracted hosted submission**, not the evidence directory.

```bash
(cd evidence && sha256sum -c SHA256SUMS)
for ext in gds lef v; do
  cmp "$S/tt_um_edgecommit.$ext" "evidence/tt_um_edgecommit.$ext" || break
done
cat "$S/commit_id.json"
```

Every checksum must say OK. Successful `cmp` prints nothing. On a mismatch stop and recheck the run ID and archive extraction path. A new build may have different file hashes. Record its own results instead of using these reference hashes.

## 2. Choose the right Google Form branch

The [official announcement](https://blog.janestreet.com/protocol-emulator-asic-competition/) links to the [submission form](https://docs.google.com/forms/d/e/1FAIpQLSedL7exSkltl9oOoXaoSXMcSUmv0WwTRk4mNAC9xCSn_HaEyQ/viewform). The technical answers have a 100-word limit where indicated. Check the branch the form shows you.

- **Built on GitHub Actions.** Give the passing **gds** run for the selected chip. The workflow generated the GDS and passed that artifact to the hosted precheck.
- **Built locally.** This separate route asks for a passing **custom_gds** run, how the layout was generated, and the matching public files. A second check of an archived hosted build can also use this action. That does not turn the hosted build into a local one.
- **Precheck incomplete or failing.** Answer honestly and identify the blocking stage. A passing documentation, FPGA, RTL or formal job cannot replace a passing hosted precheck.

To repeat the extra archived-file check, open **Actions → custom_gds → Run workflow** on the branch containing the evidence. The workflow requires the original hosted artifact to still be available in the same repository so it can compare bytes before packaging. For your own fork or new build, replace the evidence with your own hosted files, metadata and digests. A failure to download expired evidence is a provenance problem. Rerun the complete build and use the resulting files together.

## 3. Review terms and decisions

Read [LICENSE](../LICENSE), [LICENSE.Apache-2.0](../LICENSE.Apache-2.0), [NOTICE](../NOTICE) and [Tiny Tapeout terms §4.1](https://tinytapeout.com/terms/). The original project and new design and documentation use MIT. Included third-party material carries Apache-2.0 notices. Keep the license files and attributions in redistributions. Check that you have rights to every contribution.

Enter the main contact and email, team members with status and affiliation, and shipping country privately. Decide whether you can help with non-functional fixes for March 2027. Choose how to handle publicity and credit. If you want team-only credit, one possible line is “CircuitalSociety — EdgeCommit.” Only include individual names and email addresses for recruiting with their permission. Comments are optional. Review the shuttle commitment yourself before accepting any terms. The announced deadline is **January 18, 2027, 11:59 pm Anywhere on Earth**.
