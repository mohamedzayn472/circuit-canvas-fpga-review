const fs = require('fs');
const path = require('path');

function main() {
  const repoRoot = path.join(__dirname, '..', '..');
  const srcDir = process.env.AICHD_RESULTS_DIR || path.join(repoRoot, 'rtl_gate_estimator', 'results');
  const docsDir = path.join(repoRoot, 'rtl_gate_estimator', 'docs');
  const targetDataDir = process.env.AICHD_DASHBOARD_DATA_DIR || path.join(__dirname, '..', 'data');
  const targetPublicDir = process.env.AICHD_DASHBOARD_PUBLIC_DATA_DIR || path.join(__dirname, '..', 'public', 'data');

  fs.mkdirSync(targetDataDir, { recursive: true });
  fs.mkdirSync(targetPublicDir, { recursive: true });

  const manifestPath = path.join(srcDir, 'manifest.json');
  if (!fs.existsSync(manifestPath)) {
    console.error(`❌ Build aborted: missing required manifest at ${manifestPath}`);
    process.exit(1);
  }

  let manifest;
  try {
    manifest = JSON.parse(fs.readFileSync(manifestPath, 'utf-8'));
  } catch (err) {
    console.error(`❌ Build aborted: invalid manifest.json (${err.message})`);
    process.exit(1);
  }

  const expectedRunId = manifest.run_id;
  const expectedSha = manifest.model && manifest.model.sha256;
  const expectedNumFeatures = manifest.model && manifest.model.num_features;
  if (!expectedRunId || !expectedSha || !expectedNumFeatures) {
    console.error('❌ Build aborted: manifest.json missing run_id, model.sha256, or model.num_features.');
    process.exit(1);
  }

  const stampedFiles = [
    'training_metrics.json',
    'model_comparison.json',
    'faithfulness_report.json',
    'faithfulness_report_permutation.json',
    'latency_benchmark.json',
    'learning_curve.json',
    'cv_results.json',
    'real_rtl_evaluation.json',
    'heldout_families_evaluation.json',
    'ablation_study_results.json',
    'shap_values.json',
    'permutation_importance.json',
    'pipeline_summary.json',
  ];

  const unstampedRequired = ['manifest.json', 'historical_reconciliation.json'];

  const validateStamped = (filename, parsed) => {
    if (Array.isArray(parsed)) {
      if (parsed.length === 0) {
        throw new Error(`${filename} is an empty array`);
      }
      for (const item of parsed) {
        if (!item || item.run_id !== expectedRunId || item.model_sha256 !== expectedSha) {
          throw new Error(`${filename} contains entry with mismatched run_id/model_sha256`);
        }
      }
    } else if (parsed && typeof parsed === 'object') {
      if (parsed.run_id !== expectedRunId || parsed.model_sha256 !== expectedSha) {
        throw new Error(
          `${filename} run_id/model_sha256 mismatch (got run_id=${parsed.run_id}, sha=${parsed.model_sha256}; expected ${expectedRunId}, ${expectedSha})`
        );
      }
    } else {
      throw new Error(`${filename} has unsupported JSON root type`);
    }
  };

  console.log(`🔄 Syncing verified artifacts for run_id=${expectedRunId} (${expectedNumFeatures} features)...`);

  for (const file of [...unstampedRequired, ...stampedFiles]) {
    const src = path.join(srcDir, file);
    if (!fs.existsSync(src)) {
      console.error(`❌ Build aborted: required artifact missing: ${src}`);
      process.exit(1);
    }

    let parsed;
    try {
      parsed = JSON.parse(fs.readFileSync(src, 'utf-8'));
    } catch (err) {
      console.error(`❌ Build aborted: malformed JSON in ${file}: ${err.message}`);
      process.exit(1);
    }

    if (stampedFiles.includes(file)) {
      try {
        validateStamped(file, parsed);
      } catch (err) {
        console.error(`❌ Build aborted: ${err.message}`);
        process.exit(1);
      }
    }

    if (file === 'training_metrics.json' && parsed.num_features !== expectedNumFeatures) {
      console.error(`❌ Build aborted: training_metrics.num_features (${parsed.num_features}) !== manifest (${expectedNumFeatures})`);
      process.exit(1);
    }
    if (file === 'shap_values.json' && (!Array.isArray(parsed.feature_names) || parsed.feature_names.length !== expectedNumFeatures)) {
      console.error(`❌ Build aborted: shap_values.feature_names count mismatch`);
      process.exit(1);
    }
    if (file === 'ablation_study_results.json' && (!Array.isArray(parsed) || parsed.length !== expectedNumFeatures)) {
      console.error(`❌ Build aborted: ablation_study_results feature count (${parsed.length}) !== manifest (${expectedNumFeatures})`);
      process.exit(1);
    }
    if (file === 'faithfulness_report.json' && parsed.correlation_metrics?.num_features !== expectedNumFeatures) {
      console.error(`❌ Build aborted: faithfulness_report num_features mismatch`);
      process.exit(1);
    }

    fs.copyFileSync(src, path.join(targetDataDir, file));
    fs.copyFileSync(src, path.join(targetPublicDir, file));
    console.log(`  ✓ Synced & verified ${file}`);
  }

  const mdFiles = [
    { src: path.join(docsDir, 'system_architecture.md'), target: 'system_architecture.md' },
    { src: path.join(docsDir, 'related_work_comparison.md'), target: 'related_work_comparison.md' },
    { src: path.join(repoRoot, 'rtl_gate_estimator', 'PROJECT_SUMMARY_FOR_REVIEW.md'), target: 'PROJECT_SUMMARY_FOR_REVIEW.md' },
    { src: path.join(repoRoot, 'README.md'), target: 'README.md' },
  ];

  for (const { src, target } of mdFiles) {
    if (!fs.existsSync(src)) {
      console.error(`❌ Build aborted: required doc missing: ${src}`);
      process.exit(1);
    }
    fs.copyFileSync(src, path.join(targetDataDir, target));
    fs.copyFileSync(src, path.join(targetPublicDir, target));
    console.log(`  ✓ Synced doc ${target}`);
  }

  console.log('✅ All verified project artifacts and docs synced cleanly!');
}

main();
