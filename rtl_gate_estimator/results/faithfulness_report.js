window.FAITHFULNESS_REPORT = {
  "method": "shap",
  "metric_type": "global_rank_agreement_score",
  "formula": "0.4 * ((spearman + 1) / 2) + 0.3 * ((kendall + 1) / 2) + 0.3 * mean(top_k_overlap_ratios)",
  "evaluated_cohort_size": 100,
  "perturbation_protocol": "mean_replacement",
  "faithfulness_score": 0.9546984017378044,
  "correlation_metrics": {
    "spearman_correlation": 0.9633162142333087,
    "spearman_p_value": 1.0887061890229624e-18,
    "kendall_correlation": 0.8580121703853955,
    "kendall_p_value": 6.594988783994376e-12,
    "num_features": 32
  },
  "overlap_metrics": {
    "top_5_overlap": 5,
    "top_5_k": 5,
    "top_5_overlap_ratio": 1.0,
    "top_5_features": [
      "est_mul_bit_area",
      "mem_mux_tree_bits",
      "mem_total_bits",
      "bitwidth_avg",
      "est_add_sub_bit_work"
    ],
    "top_10_overlap": 9,
    "top_10_k": 10,
    "top_10_overlap_ratio": 0.9,
    "top_10_features": [
      "est_mul_bit_area",
      "mem_mux_tree_bits",
      "mem_total_bits",
      "bitwidth_avg",
      "est_add_sub_bit_work",
      "bitwidth_max",
      "complex_chars",
      "struct_num_inputs",
      "complex_lines"
    ],
    "top_15_overlap": 14,
    "top_15_k": 15,
    "top_15_overlap_ratio": 0.9333333333333333,
    "top_15_features": [
      "est_mul_bit_area",
      "mem_mux_tree_bits",
      "mem_total_bits",
      "bitwidth_avg",
      "est_add_sub_bit_work",
      "bitwidth_max",
      "complex_chars",
      "struct_num_inputs",
      "complex_lines",
      "complex_compare_ops",
      "complex_mux_ops",
      "complex_proc_assigns",
      "complex_mul_ops",
      "struct_num_wires"
    ]
  },
  "explanation_ranking": [
    {
      "rank": 1,
      "feature": "est_mul_bit_area",
      "score": 92.02576747919518
    },
    {
      "rank": 2,
      "feature": "mem_mux_tree_bits",
      "score": 50.98213517438854
    },
    {
      "rank": 3,
      "feature": "mem_total_bits",
      "score": 49.49454492163864
    },
    {
      "rank": 4,
      "feature": "bitwidth_avg",
      "score": 45.36530519035325
    },
    {
      "rank": 5,
      "feature": "est_add_sub_bit_work",
      "score": 20.58568205983823
    },
    {
      "rank": 6,
      "feature": "bitwidth_max",
      "score": 14.272356914822492
    },
    {
      "rank": 7,
      "feature": "complex_chars",
      "score": 4.430434179350496
    },
    {
      "rank": 8,
      "feature": "struct_num_inputs",
      "score": 3.365718072263071
    },
    {
      "rank": 9,
      "feature": "complex_lines",
      "score": 2.938490339934567
    },
    {
      "rank": 10,
      "feature": "complex_compare_ops",
      "score": 2.6196064158107224
    },
    {
      "rank": 11,
      "feature": "complex_mux_ops",
      "score": 1.9166559989941963
    },
    {
      "rank": 12,
      "feature": "complex_proc_assigns",
      "score": 1.8842455680375851
    },
    {
      "rank": 13,
      "feature": "mem_array_count",
      "score": 1.7019074186514547
    },
    {
      "rank": 14,
      "feature": "complex_mul_ops",
      "score": 1.6464288372263913
    },
    {
      "rank": 15,
      "feature": "struct_num_wires",
      "score": 1.2782516291800718
    },
    {
      "rank": 16,
      "feature": "complex_add_ops",
      "score": 0.7438284483885154
    },
    {
      "rank": 17,
      "feature": "struct_num_outputs",
      "score": 0.6852557589499597
    },
    {
      "rank": 18,
      "feature": "complex_or_gates",
      "score": 0.4427893040864584
    },
    {
      "rank": 19,
      "feature": "complex_xor_gates",
      "score": 0.417208129615147
    },
    {
      "rank": 20,
      "feature": "complex_shift_ops",
      "score": 0.3729658600126239
    },
    {
      "rank": 21,
      "feature": "complex_concat_ops",
      "score": 0.3348344835236574
    },
    {
      "rank": 22,
      "feature": "complex_always_blocks",
      "score": 0.3005061966661947
    },
    {
      "rank": 23,
      "feature": "est_seq_ff_bits",
      "score": 0.2685710038402671
    },
    {
      "rank": 24,
      "feature": "complex_sub_ops",
      "score": 0.1867684544961528
    },
    {
      "rank": 25,
      "feature": "complex_and_gates",
      "score": 0.15006250484197367
    },
    {
      "rank": 26,
      "feature": "complex_not_gates",
      "score": 0.12642435454091852
    },
    {
      "rank": 27,
      "feature": "complex_nand_gates",
      "score": 0.12178356478224671
    },
    {
      "rank": 28,
      "feature": "complex_nor_gates",
      "score": 0.11413480368604956
    },
    {
      "rank": 29,
      "feature": "complex_case_branches",
      "score": 0.10185649274949485
    },
    {
      "rank": 30,
      "feature": "struct_generate_iters",
      "score": 0.0
    },
    {
      "rank": 31,
      "feature": "struct_num_instances",
      "score": 0.0
    },
    {
      "rank": 32,
      "feature": "est_var_shift_work",
      "score": 0.0
    }
  ],
  "ablation_ranking": [
    {
      "rank": 1,
      "feature": "est_mul_bit_area",
      "score": 63.44645434479485
    },
    {
      "rank": 2,
      "feature": "bitwidth_avg",
      "score": 40.12145988495655
    },
    {
      "rank": 3,
      "feature": "mem_mux_tree_bits",
      "score": 39.008263367937616
    },
    {
      "rank": 4,
      "feature": "mem_total_bits",
      "score": 31.033437552697293
    },
    {
      "rank": 5,
      "feature": "est_add_sub_bit_work",
      "score": 17.754601427731114
    },
    {
      "rank": 6,
      "feature": "bitwidth_max",
      "score": 11.694488461954709
    },
    {
      "rank": 7,
      "feature": "complex_chars",
      "score": 6.367366138358373
    },
    {
      "rank": 8,
      "feature": "complex_lines",
      "score": 3.7458549767234017
    },
    {
      "rank": 9,
      "feature": "struct_num_inputs",
      "score": 3.469659253824607
    },
    {
      "rank": 10,
      "feature": "struct_num_wires",
      "score": 2.5442437471352184
    },
    {
      "rank": 11,
      "feature": "complex_compare_ops",
      "score": 2.0935100854419932
    },
    {
      "rank": 12,
      "feature": "complex_mux_ops",
      "score": 1.8683743611111132
    },
    {
      "rank": 13,
      "feature": "complex_proc_assigns",
      "score": 1.5082776787379288
    },
    {
      "rank": 14,
      "feature": "complex_xor_gates",
      "score": 1.4894503143196667
    },
    {
      "rank": 15,
      "feature": "complex_mul_ops",
      "score": 1.1421034523809528
    },
    {
      "rank": 16,
      "feature": "mem_array_count",
      "score": 1.1310400555555549
    },
    {
      "rank": 17,
      "feature": "complex_or_gates",
      "score": 0.8320124011544016
    },
    {
      "rank": 18,
      "feature": "struct_num_outputs",
      "score": 0.8296070856104681
    },
    {
      "rank": 19,
      "feature": "complex_add_ops",
      "score": 0.82489171825397
    },
    {
      "rank": 20,
      "feature": "complex_and_gates",
      "score": 0.6675028030303043
    },
    {
      "rank": 21,
      "feature": "est_seq_ff_bits",
      "score": 0.5175072764057401
    },
    {
      "rank": 22,
      "feature": "complex_shift_ops",
      "score": 0.5070212301587302
    },
    {
      "rank": 23,
      "feature": "complex_sub_ops",
      "score": 0.2740618423520922
    },
    {
      "rank": 24,
      "feature": "complex_nand_gates",
      "score": 0.2692652139804637
    },
    {
      "rank": 25,
      "feature": "complex_nor_gates",
      "score": 0.24307953232878213
    },
    {
      "rank": 26,
      "feature": "complex_always_blocks",
      "score": 0.2078570476190473
    },
    {
      "rank": 27,
      "feature": "complex_not_gates",
      "score": 0.18348911319966552
    },
    {
      "rank": 28,
      "feature": "complex_concat_ops",
      "score": 0.13437583831519356
    },
    {
      "rank": 29,
      "feature": "complex_case_branches",
      "score": 0.08251677777777798
    },
    {
      "rank": 30,
      "feature": "struct_num_instances",
      "score": 0.0
    },
    {
      "rank": 31,
      "feature": "struct_generate_iters",
      "score": 0.0
    },
    {
      "rank": 32,
      "feature": "est_var_shift_work",
      "score": 0.0
    }
  ],
  "interpretation": "High rank agreement - SHAP global feature ordering aligns closely with mean-replacement ablation"
};