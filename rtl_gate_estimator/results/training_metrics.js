window.TRAINING_METRICS = {
  "run_id": "run-20261127T163247Z-19275650",
  "timestamp": "2026-11-27T16:32:48.157663+00:00",
  "model_type": "RandomForest",
  "target": "gate_count",
  "label_unit": "generic_yosys_cells",
  "num_features": 32,
  "feature_columns": [
    "struct_num_inputs",
    "struct_num_outputs",
    "struct_num_wires",
    "struct_num_instances",
    "struct_generate_iters",
    "complex_and_gates",
    "complex_or_gates",
    "complex_xor_gates",
    "complex_not_gates",
    "complex_nand_gates",
    "complex_nor_gates",
    "complex_add_ops",
    "complex_sub_ops",
    "complex_mul_ops",
    "complex_compare_ops",
    "complex_shift_ops",
    "complex_mux_ops",
    "complex_concat_ops",
    "complex_always_blocks",
    "complex_proc_assigns",
    "complex_case_branches",
    "complex_lines",
    "complex_chars",
    "bitwidth_avg",
    "bitwidth_max",
    "mem_array_count",
    "mem_total_bits",
    "mem_mux_tree_bits",
    "est_mul_bit_area",
    "est_add_sub_bit_work",
    "est_var_shift_work",
    "est_seq_ff_bits"
  ],
  "split_sizes": {
    "train": 350,
    "val": 75,
    "test": 75
  },
  "metrics": {
    "train": {
      "mse": 1109.3534266659651,
      "rmse": 33.30695763149143,
      "mae": 16.323941554293285,
      "median_ae": 4.1173125000000095,
      "r2": 0.9906729598551527
    },
    "val": {
      "mse": 5740.361536048613,
      "rmse": 75.76517363570557,
      "mae": 40.63313718760312,
      "median_ae": 9.050761904761906,
      "r2": 0.9642888290877014
    },
    "test": {
      "mse": 1946.489603156953,
      "rmse": 44.119039009898586,
      "mae": 20.933592432152746,
      "median_ae": 4.436450918964077,
      "r2": 0.9820152945897149
    }
  },
  "mean_baseline": {
    "val": {
      "train_mean_prediction": 182.55142857142857,
      "mse": 161675.3219782313,
      "rmse": 402.08869914265347,
      "mae": 252.8587047619047,
      "r2": -0.005792931195724105
    },
    "test": {
      "train_mean_prediction": 182.55142857142857,
      "mse": 110934.76974965988,
      "rmse": 333.0687162578615,
      "mae": 217.1349714285714,
      "r2": -0.024988343359035214
    }
  },
  "feature_importance": [
    {
      "feature": "est_mul_bit_area",
      "importance": 0.3894074279344249
    },
    {
      "feature": "mem_total_bits",
      "importance": 0.2232348943212356
    },
    {
      "feature": "mem_mux_tree_bits",
      "importance": 0.20154682402448457
    },
    {
      "feature": "bitwidth_avg",
      "importance": 0.09581420646587853
    },
    {
      "feature": "bitwidth_max",
      "importance": 0.04060062536149032
    },
    {
      "feature": "est_add_sub_bit_work",
      "importance": 0.022156090780822417
    },
    {
      "feature": "complex_chars",
      "importance": 0.007010013672268072
    },
    {
      "feature": "complex_lines",
      "importance": 0.002816054421769204
    },
    {
      "feature": "mem_array_count",
      "importance": 0.002371889845135116
    },
    {
      "feature": "complex_compare_ops",
      "importance": 0.002168880877879632
    },
    {
      "feature": "struct_num_inputs",
      "importance": 0.0020940882909812534
    },
    {
      "feature": "complex_mux_ops",
      "importance": 0.002015046772361271
    },
    {
      "feature": "complex_proc_assigns",
      "importance": 0.0012512018679659309
    },
    {
      "feature": "struct_num_wires",
      "importance": 0.0012466083060889129
    },
    {
      "feature": "complex_add_ops",
      "importance": 0.0010976266406924418
    },
    {
      "feature": "complex_mul_ops",
      "importance": 0.0008519540722893307
    },
    {
      "feature": "complex_xor_gates",
      "importance": 0.0007966867522902976
    },
    {
      "feature": "complex_shift_ops",
      "importance": 0.000766289699394658
    },
    {
      "feature": "est_seq_ff_bits",
      "importance": 0.0005490095465035494
    },
    {
      "feature": "complex_or_gates",
      "importance": 0.00044039765980023694
    },
    {
      "feature": "complex_sub_ops",
      "importance": 0.0003976332508155736
    },
    {
      "feature": "struct_num_outputs",
      "importance": 0.00035612234518589295
    },
    {
      "feature": "complex_concat_ops",
      "importance": 0.0003510885815552997
    },
    {
      "feature": "complex_and_gates",
      "importance": 0.00029597351664448343
    },
    {
      "feature": "complex_case_branches",
      "importance": 0.00012755087192046314
    },
    {
      "feature": "complex_nor_gates",
      "importance": 7.0005600422398e-05
    },
    {
      "feature": "complex_nand_gates",
      "importance": 5.9032782859050514e-05
    },
    {
      "feature": "complex_always_blocks",
      "importance": 5.4922055031681916e-05
    },
    {
      "feature": "complex_not_gates",
      "importance": 5.185368180884303e-05
    },
    {
      "feature": "struct_num_instances",
      "importance": 0.0
    },
    {
      "feature": "struct_generate_iters",
      "importance": 0.0
    },
    {
      "feature": "est_var_shift_work",
      "importance": 0.0
    }
  ],
  "hyperparameters": {
    "n_estimators": 200,
    "max_depth": 20,
    "min_samples_split": 5,
    "min_samples_leaf": 2,
    "random_state": 42
  }
};