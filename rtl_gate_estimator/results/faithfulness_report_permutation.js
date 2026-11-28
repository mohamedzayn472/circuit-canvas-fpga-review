const FAITHFULNESS_REPORT_PERMUTATION = {
  "method": "permutation",
  "metric_type": "global_rank_agreement_score",
  "formula": "0.4 * ((spearman + 1) / 2) + 0.3 * ((kendall + 1) / 2) + 0.3 * mean(top_k_overlap_ratios)",
  "evaluated_cohort_size": 500,
  "perturbation_protocol": "mean_replacement",
  "faithfulness_score": 0.9484935191978479,
  "correlation_metrics": {
    "spearman_correlation": 0.9625825385179747,
    "spearman_p_value": 1.4580998507496258e-18,
    "kendall_correlation": 0.8620689655172413,
    "kendall_p_value": 5.250602225839343e-12,
    "num_features": 32
  },
  "overlap_metrics": {
    "top_5_overlap": 5,
    "top_5_k": 5,
    "top_5_overlap_ratio": 1.0,
    "top_5_features": [
      "est_mul_bit_area",
      "mem_total_bits",
      "mem_mux_tree_bits",
      "bitwidth_avg",
      "est_add_sub_bit_work"
    ],
    "top_10_overlap": 9,
    "top_10_k": 10,
    "top_10_overlap_ratio": 0.9,
    "top_10_features": [
      "est_mul_bit_area",
      "mem_total_bits",
      "mem_mux_tree_bits",
      "bitwidth_avg",
      "est_add_sub_bit_work",
      "bitwidth_max",
      "complex_chars",
      "struct_num_inputs",
      "complex_lines"
    ],
    "top_15_overlap": 13,
    "top_15_k": 15,
    "top_15_overlap_ratio": 0.8666666666666667,
    "top_15_features": [
      "est_mul_bit_area",
      "mem_total_bits",
      "mem_mux_tree_bits",
      "bitwidth_avg",
      "est_add_sub_bit_work",
      "bitwidth_max",
      "complex_chars",
      "struct_num_inputs",
      "complex_lines",
      "complex_compare_ops",
      "complex_mux_ops",
      "complex_proc_assigns",
      "struct_num_wires"
    ]
  },
  "explanation_ranking": [
    {
      "rank": 1,
      "feature": "est_mul_bit_area",
      "score": 76898.2592632579
    },
    {
      "rank": 2,
      "feature": "mem_total_bits",
      "score": 28619.62548761478
    },
    {
      "rank": 3,
      "feature": "mem_mux_tree_bits",
      "score": 28142.717819275585
    },
    {
      "rank": 4,
      "feature": "bitwidth_avg",
      "score": 8163.045174034324
    },
    {
      "rank": 5,
      "feature": "est_add_sub_bit_work",
      "score": 2878.691852422043
    },
    {
      "rank": 6,
      "feature": "bitwidth_max",
      "score": 1695.7050455684894
    },
    {
      "rank": 7,
      "feature": "complex_chars",
      "score": 481.50278248971455
    },
    {
      "rank": 8,
      "feature": "struct_num_inputs",
      "score": 153.1280045252438
    },
    {
      "rank": 9,
      "feature": "complex_lines",
      "score": 144.4238761481463
    },
    {
      "rank": 10,
      "feature": "complex_compare_ops",
      "score": 134.44225103770216
    },
    {
      "rank": 11,
      "feature": "complex_mux_ops",
      "score": 78.85636956087816
    },
    {
      "rank": 12,
      "feature": "complex_proc_assigns",
      "score": 63.24543758404675
    },
    {
      "rank": 13,
      "feature": "mem_array_count",
      "score": 60.37601972998773
    },
    {
      "rank": 14,
      "feature": "complex_add_ops",
      "score": 52.99744613905739
    },
    {
      "rank": 15,
      "feature": "struct_num_wires",
      "score": 49.87722404463468
    },
    {
      "rank": 16,
      "feature": "complex_or_gates",
      "score": 45.59921344034776
    },
    {
      "rank": 17,
      "feature": "complex_shift_ops",
      "score": 43.58422332846262
    },
    {
      "rank": 18,
      "feature": "complex_mul_ops",
      "score": 32.8421545943198
    },
    {
      "rank": 19,
      "feature": "struct_num_outputs",
      "score": 25.65945006293523
    },
    {
      "rank": 20,
      "feature": "complex_xor_gates",
      "score": 18.744808910442565
    },
    {
      "rank": 21,
      "feature": "complex_sub_ops",
      "score": 13.074499729267108
    },
    {
      "rank": 22,
      "feature": "est_seq_ff_bits",
      "score": 10.308155547685919
    },
    {
      "rank": 23,
      "feature": "complex_nor_gates",
      "score": 9.79529491714511
    },
    {
      "rank": 24,
      "feature": "complex_concat_ops",
      "score": 7.412100155871622
    },
    {
      "rank": 25,
      "feature": "complex_and_gates",
      "score": 7.2893397520095276
    },
    {
      "rank": 26,
      "feature": "complex_nand_gates",
      "score": 4.390929239489242
    },
    {
      "rank": 27,
      "feature": "complex_always_blocks",
      "score": 3.4580096824965265
    },
    {
      "rank": 28,
      "feature": "complex_case_branches",
      "score": 2.6578117373690704
    },
    {
      "rank": 29,
      "feature": "complex_not_gates",
      "score": 1.7565946576272382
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
  "interpretation": "High rank agreement - PERMUTATION global feature ordering aligns closely with mean-replacement ablation"
};
