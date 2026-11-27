import argparse
import math
from pathlib import Path

import numpy as np

from fitting_parameters.reporting import (
    build_fit_dataset_info,
    build_fit_output_paths,
    export_fit_summary,
    plot_circuit_fits,
    plot_fit_residuals,
)

from fitting_parameters.train_refactored import LEAST_SQUARES_SETTINGS, FINAL_LEAST_SQUARES_SETTINGS, compare_circuits, count_models_by_num_params
from fitting_parameters.train_refactored import (
    COMBINATORIAL_ARRANGEMENT_WEIGHT, COMBINATORIAL_ELEMENT_WEIGHT,
    INITIAL_MAX_NFEV_PER_PARAMETER, NUMBER_INITIAL_STARTS, RANDOM_SEED,
    RESIDUAL_SCALE, _residual_scales,
)
from Circuit_generation.circuit_export import load_circuits
from fitting_parameters.load_data import (
    load_pcl_spectrum,
    load_simulation_ground_truth,
    load_spectrum,
    load_spectrum_direct,
    raw_impedance,
    uniform_frequency_indices,
)
from fitting_parameters.model_selection import normalize_sigma
from Circuit_generation.circuit_class import (
    CPE, Inductor, Parallel, Resistor, Series, SeriesResistance, Warburg,
)

PROJECT_DIR = Path(__file__).resolve().parent
SAVE_RESULTS = False

# ---------------------------------------------------------------------------
# SELECT INPUT FORMAT
# ---------------------------------------------------------------------------

# Use "raw" for bank4 files containing curr, batt_1, batt_2, etc.
# Use "spectrum" for files containing F and Z.
# Use "spectrum_direct" to fit one unaggregated Z column per frequency block.
# Use "simulated" for output from data/simulation/run_simulation.py. The
# bundled sample keeps a clean clone runnable without external measurements.
# Use "pcl" for processed battery dictionaries with frequency/Z at indices 0/1.
DATA_MODE = "spectrum"


# ---------------------------------------------------------------------------
# DATA FILES
# ---------------------------------------------------------------------------

RAW_DATA_PATH = (
    PROJECT_DIR
    / "data"
    / "battery"
    #/ "bank3_20260208-084547_1.npz"
    #/ "bank4_20260208-184533_1.npz"
    #/ "bank2_20260207-224617_0.01.npz"
)

BATTERY_CHANNEL = "batt_1" #bank3 battery 5 is weird, ask Pavle

PCL_DATA_PATH = (
    PROJECT_DIR
    / "data"
    / "battery"
    / "EIS_mitja"
    #/ "eis_bank1_20251126-004055.pcl"
    #/ "eis_bank1_20251112-103715.pcl"
    #/ "eis_bank1_20251027-171541.pcl" #zelo cuden dataset
    #/ "eis_bank1_20251112-103715.pcl"
    / "eis_bank1_20251016-084621.pcl" #REPORT BASELINE DATA
)
#eis_bank1_20251112-103715
PCL_BATTERY_CHANNEL = "batt_1"

SPECTRUM_DATA_PATH = (
    PROJECT_DIR
    / "data"
    / "spectrum"
    #/ "eis_20200224_190006.npz" #tu se re-fitting cudno obnasa
    #/ "eis_20200227_030006.npz"
    #/ "eis_20200226_150005.npz"
    #/ "eis_20200227_070006.npz"
    #/ "eis_20200226_190006.npz"
    / "eis_20200226_230006.npz" #REPORT BASELINE DATA

)

SIMULATED_DATA_PATH = (
    PROJECT_DIR
    / "data"
    / "simulation"
    / "generated"
    / "simulated_spectrum_012.npz"
)


# ---------------------------------------------------------------------------
# GENERATED CIRCUITS
# ---------------------------------------------------------------------------

#grammar_type = "compact_hybrid"
grammar_type ="no_G_relaxed"
nr_elements = 5


# Refine every circuit with MSE <= best first-round MSE * (1 + this margin).
REOPTIMIZATION_ERROR_MARGIN = 0.20  # 20%; plots still show only the top five.
FILENAME_PREFIX = "lin_opt_no_scale"
FILENAME_SUFFIX = "first_round" #fixed_starting_values_no_normalization
FILENAME_SUFFIX_REOPTIMIZED = "reoptimized_leastSquares" #fixed_starting_values_no_normalization
PLOT_TITLE = "Nyquist plot with stratified random starting values, normalized residuals and more robust solver"
PLOT_TITLE_REOPTIMIZED = "Top circuits after reoptimization"

collection_name = f"{FILENAME_PREFIX}{grammar_type}"

CIRCUIT_PATH = (PROJECT_DIR
    / "data"
    / "circuits"
    / f"{grammar_type}_elements_{nr_elements}.json"
)

def positive_float(value: str) -> float:
    """Parse a finite positive command-line value."""
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be finite and greater than zero")
    return number


def nonnegative_float(value: str) -> float:
    """Parse a finite nonnegative command-line value."""
    number = float(value)
    if not math.isfinite(number) or number < 0:
        raise argparse.ArgumentTypeError("must be finite and nonnegative")
    return number


def positive_int(value: str) -> int:
    """Parse a positive integer."""
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


def nonnegative_int(value: str) -> int:
    """Parse a nonnegative random seed."""
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be nonnegative")
    return number


def build_parser() -> argparse.ArgumentParser:
    """Expose data, fitting, and reporting options without changing globals."""
    parser = argparse.ArgumentParser(description="Fit and rank impedance circuits.", formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--data-mode", choices=("raw", "spectrum", "spectrum_direct", "simulated", "pcl"), default=DATA_MODE)
    parser.add_argument("--data-path", type=Path, help="Input file; defaults to the configured path for the selected mode")
    parser.add_argument("--channel", help="Battery channel for raw/PCL data")
    parser.add_argument("--spectrum-column-index", type=nonnegative_int, help="Repeat column for spectrum_direct; defaults to the middle column of each block")
    parser.add_argument("--circuit-path", type=Path, help="Circuit JSON; otherwise derived from grammar and elements")
    parser.add_argument("--grammar", default=grammar_type, help="Circuit collection name")
    parser.add_argument("--elements", type=positive_int, default=nr_elements)
    parser.add_argument("--residual-scale", choices=("unscaled", "relative", "magnitude", "scatter"), default=RESIDUAL_SCALE)
    parser.add_argument("--scatter-floor", type=nonnegative_float, default=0, help="Floor passed to normalize_sigma. Only used in data-scaling")
    parser.add_argument("--number-starts", type=positive_int, help = "Number of stratified initial values. Default 5",default=NUMBER_INITIAL_STARTS)
    parser.add_argument("--random-seed", type=nonnegative_int, default=RANDOM_SEED, metavar="SEED")
    parser.add_argument("--reoptimization-error-margin", type=nonnegative_float, help = "Fractional margin for first-round error metrics when selecting circuits for refinement",default=REOPTIMIZATION_ERROR_MARGIN)
    parser.add_argument("--refine-all", action="store_true", help="Refine every fitted circuit, ignoring the first-round selection margin")
    parser.add_argument(
        "--combinatorial-element-weight", type=nonnegative_float,
        default=COMBINATORIAL_ELEMENT_WEIGHT,
        help="Penalty per primitive circuit element in the combinatorial score",
    )
    parser.add_argument(
        "--combinatorial-arrangement-weight", type=nonnegative_float,
        default=COMBINATORIAL_ARRANGEMENT_WEIGHT,
        help="Weight on log(distinct arrangements) in the combinatorial score",
    )
    parser.add_argument(
        "--f-scale",
        type=positive_float,
        default=LEAST_SQUARES_SETTINGS["f_scale"],
        help="Robust-loss transition scale used in both fitting stages; ignored by linear loss",
    )
    parser.add_argument(
        "--loss", choices=("soft_l1", "linear"),
        default=LEAST_SQUARES_SETTINGS["loss"],
        help="Least-squares loss used in both fitting stages",
    )

    parser.add_argument("--save-results", action=argparse.BooleanOptionalAction, default=SAVE_RESULTS)
    parser.add_argument("--show-plots", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--show-residual-plots", action=argparse.BooleanOptionalAction, default=False)
    parser.add_argument("--output-root", type=Path, default=PROJECT_DIR, help="Parent directory for the Results tree")
    parser.add_argument("--filename-prefix", default=FILENAME_PREFIX)
    parser.add_argument("--filename-suffix", default=FILENAME_SUFFIX)
    parser.add_argument("--final-filename-suffix", default=FILENAME_SUFFIX_REOPTIMIZED)
    parser.add_argument("--plot-title", default="Nyquist plot with stratified random starting values and normalized residuals")
    parser.add_argument("--final-plot-title", default="Top circuits after reoptimization")
    ranking_choices = (
        "optimizer_value", "bic", "lp_bic", "scaled_lp_bic",
        "lp_ebic", "ebic", "mse", "lp_error", "combinatorial_score",
    )
    parser.add_argument("--sort-first-round", default="optimizer_value", help="Metric for first-round ranking and refinement selection", choices=ranking_choices)
    parser.add_argument("--sort-second-round", default="bic", help="Metric for ranking refined circuits", choices=ranking_choices)
    return parser


def main(argv: list[str] | None = None) -> None:
    """Load the configured data, fit circuits, and report the results."""
    args = build_parser().parse_args(argv)
    DATA_MODE = args.data_mode
    SAVE_RESULTS = args.save_results
    RESIDUAL_SCALE = args.residual_scale
    grammar_type, nr_elements = args.grammar, args.elements
    filename_prefix = args.filename_prefix
    output_filename_prefix = (
        f"{filename_prefix}spectrum_direct_"
        if DATA_MODE == "spectrum_direct" else filename_prefix
    )
    collection_name = f"{filename_prefix}{grammar_type}"
    CIRCUIT_PATH = (args.circuit_path or PROJECT_DIR / "data" / "circuits" / f"{grammar_type}_elements_{nr_elements}.json").resolve()
    defaults = {"raw": RAW_DATA_PATH, "pcl": PCL_DATA_PATH, "spectrum": SPECTRUM_DATA_PATH, "spectrum_direct": SPECTRUM_DATA_PATH, "simulated": SIMULATED_DATA_PATH}
    data_path = (args.data_path or defaults[DATA_MODE]).resolve()
    output_root = args.output_root.resolve()
    initial_settings = dict(LEAST_SQUARES_SETTINGS)
    final_settings = dict(FINAL_LEAST_SQUARES_SETTINGS)
    initial_settings["f_scale"] = args.f_scale
    final_settings["f_scale"] = args.f_scale
    initial_settings["loss"] = args.loss
    final_settings["loss"] = args.loss
    sort_first_round = args.sort_first_round
    sort_second_round = args.sort_second_round
    if not SAVE_RESULTS:
        print("Results will not be saved!")

    circuits = sorted(
        load_circuits(CIRCUIT_PATH),
        key=str,
    )

    print(f"Loaded {len(circuits)} circuits from:")
    print(CIRCUIT_PATH)


    # ---------------------------------------------------------------------------
    # LOAD THE SELECTED DATA FORMAT
    # ---------------------------------------------------------------------------

    selected_channel = None
    selected_spectrum_columns = None
    reference_impedance = None
    reference_circuit = None
    if DATA_MODE == "raw":
        # Raw time-domain data:
        # fs, curr, batt_1, batt_2, ...
        selected_channel = args.channel or BATTERY_CHANNEL
        frequency, measured_impedance, coherence, real_scatter, imag_scatter = raw_impedance(
            data_path,
            channel=selected_channel,
        )
        selected_data_path = data_path
        preprocessing = "FFT of repeated time-domain recordings; coherence filter and frequency downsampling"

        selected = uniform_frequency_indices(frequency, args.raw_points)
        #selected = logarithmic_frequency_indices(
        #    frequency,
        #    number_points=400,
        #)

        frequency = frequency[selected]
        measured_impedance = measured_impedance[selected]
        coherence = coherence[selected]
        real_scatter = real_scatter[selected]
        imag_scatter = imag_scatter[selected]


    elif DATA_MODE in ("spectrum", "simulated"):
        # Measured and simulated spectra share the F/Z format.
        selected_data_path = data_path
        preprocessing = "Component-wise median over repeats; remove frequencies without valid impedance"
        frequency, measured_impedance, real_scatter, imag_scatter = load_spectrum(
            selected_data_path
        )
        if DATA_MODE == "simulated":
            reference_frequency, reference_impedance, reference_circuit = (
                load_simulation_ground_truth(selected_data_path)
            )
            if not np.array_equal(reference_frequency, frequency):
                raise ValueError(
                    "Simulation ground-truth frequencies do not match the fitted spectrum"
                )

        # Coherence is not present in the F/Z files.
        coherence = None

        print(f"Loaded {DATA_MODE} F/Z impedance data from {selected_data_path}")

    elif DATA_MODE == "spectrum_direct":
        selected_data_path = data_path
        frequency, measured_impedance, real_scatter, imag_scatter, selected_spectrum_columns = load_spectrum_direct(
            selected_data_path, column_index=args.spectrum_column_index,
        )
        preprocessing = (
            "One direct impedance column per block; remove frequencies without valid impedance; "
            "repeat scatter estimated from all columns"
        )
        coherence = None
        print(
            f"Loaded direct F/Z impedance data from {selected_data_path} "
            f"(columns {selected_spectrum_columns})"
        )

    elif DATA_MODE == "pcl":
        selected_data_path = data_path
        selected_channel = args.channel or PCL_BATTERY_CHANNEL
        preprocessing = "Selected channel frequency and impedance arrays; no repeat-based uncertainty estimate"
        frequency, measured_impedance, real_scatter, imag_scatter = load_pcl_spectrum(
            selected_data_path, channel=selected_channel,
        )
        coherence = None
        print(f"Loaded PCL impedance data from {selected_data_path} ({selected_channel})")
        

    else:
        raise ValueError(
            f"Unknown DATA_MODE {DATA_MODE!r}; "
            "choose 'raw', 'spectrum', 'spectrum_direct', 'simulated', or 'pcl'"
        )


    #print(f"Frequency points: {len(frequency)}")
    #print(
    #    f"Frequency range: "
    #    f"{frequency.min():.4g}–{frequency.max():.4g} Hz"
    #)


    # ---------------------------------------------------------------------------
    # FIT AND RANK THE CIRCUITS
    # ---------------------------------------------------------------------------
    
    #this is only relevant in scatter scaling
    
    floor = args.scatter_floor
    real_smooth_scatter = normalize_sigma(real_scatter, percentage_floor=floor)#, floor)
    imag_smooth_scatter = normalize_sigma(imag_scatter, percentage_floor=floor)#, floor)
    real_residual_scale, imag_residual_scale = _residual_scales(
        measured_impedance, real_smooth_scatter, imag_smooth_scatter, RESIDUAL_SCALE,
    )
    if SAVE_RESULTS:
        dataset_info = build_fit_dataset_info(
            source_path=selected_data_path,
            mode=DATA_MODE,
            channel=selected_channel,
            preprocessing=preprocessing,
            frequency=frequency,
            measured_impedance=measured_impedance,
            loader_real_scale=real_scatter,
            loader_imag_scale=imag_scatter,
            normalized_real_scale=real_smooth_scatter,
            normalized_imag_scale=imag_smooth_scatter,
            fitting_real_divisor=real_residual_scale,
            fitting_imag_divisor=imag_residual_scale,
            coherence=coherence,
            selected_spectrum_columns=selected_spectrum_columns,
        )

    #add manual circuits here

    manual_circuit_1 = Series(children=(
        SeriesResistance("Rs"),
        Inductor("L"),
        Parallel(children=(Resistor("R1"), CPE("Q1", "alpha1"))),
        Parallel(children=(Resistor("R2"), CPE("Q2", "alpha2"))),
        Warburg("sigma3"),
    ))

    MANUAL_CIRCUIT = Series(children=(
        SeriesResistance("Rs"),
        Inductor("L"),
        Parallel(children=(Resistor("R1"), CPE("Q1", "alpha1"))),
        Parallel(children=(Resistor("R2"), CPE("Q2", "alpha2"))),
        Parallel(children=(Resistor("R3"), CPE("Q3", "alpha3"))),
    ))
    MANUAL_PARAMETER_COUNT = 8

    circuit_sizes = count_models_by_num_params(circuits)

    results, fitted_parameters, besties = compare_circuits(
        circuits=circuits,
        number_circuit_per_size=circuit_sizes,
        frequency=frequency,
        measured_impedance=measured_impedance,
        real_scatter=real_smooth_scatter,
        imag_scatter=imag_smooth_scatter,
        #real_scatter=real_scatter,
        #imag_scatter=imag_scatter,
        manual_entry=None,
        #optimizer=OPTIMIZER,
        reoptimization_error_margin=args.reoptimization_error_margin,
        scale_type=RESIDUAL_SCALE,
        least_squares_settings=initial_settings,
        final_least_squares_settings=final_settings,
        number_starts=args.number_starts, random_seed=args.random_seed,
        sort_first=sort_first_round, sort_second=sort_second_round,
        refine_all=args.refine_all,
        combinatorial_element_weight=args.combinatorial_element_weight,
        combinatorial_arrangement_weight=args.combinatorial_arrangement_weight,
    )

    # ---------------------------------------------------------------------------
    # PRINT THE BEST RESULTS
    # ---------------------------------------------------------------------------

    print(f"\nBest fitted circuits and sorted according to {sort_first_round.upper()}:\n")

    for rank, result in enumerate(results[:5], start=1):
        print(f"{rank}. {result['circuit']}")
        print(f"   BIC: {result['bic']:.4f}")
        print(
            f"   Combinatorial score: {result['combinatorial_score']:.4f} "
            f"(arrangements: {result['arrangement_count']}, "
            f"W_E: {args.combinatorial_element_weight}, "
            f"W_Arr: {args.combinatorial_arrangement_weight})"
        )
        #print(f"   lp_error: {result['lp_error']:.6g}")
        #print(f"   Random start: {result['rand_start']}")
        print(f"   EBIC: {result['ebic']:.6g}")
        print(f"   MSE: {result['mse']:.6g}")
        print(f"   Optimizer value: {result['optimizer_value']:.6g}")
        print(f"   Scaled LP-BIC: {result['scaled_lp_bic']:.6g}")
        print(f"   RelMSE: {result['relative_mse']:.6g}")
        print(f"   Success: {result['success']}")
        print(f"   Parameters: {result['parameters']}")
        print()

    print(f"\nBest 5 reoptimized and sorted according to {sort_second_round.upper()}:\n")
    for rank, result in enumerate(besties[:5], start=1):
        print(f"{rank}. {result['circuit']}")
        print(f"   Parameters: {result['parameters']}")
        print(f"   BIC: {result['bic']:.4f}")
        print(f"   Combinatorial score: {result['combinatorial_score']:.4f} (arrangements: {result['arrangement_count']})")
        print(f"   EBIC: {result['ebic']:.6g}")
        #print(f"   Random start: {result['rand_start']}")
        print(f"   RelMSE: {result['relative_mse']:.6g}")
        print(f"   MSE: {result['mse']:.6g}")
        print(f"   Optimizer value: {result['optimizer_value']:.6g}")
        print(f"   Scaled LP-BIC: {result['scaled_lp_bic']:.6g}")
        print(f"   Success: {result['success']}")
        #print(f"   Parameters: {result['parameters']}")
        #print()
    # ---------------------------------------------------------------------------
    # PLOT THE BEST RESULTS
    # -----------------------


    plot_path, summary_path = build_fit_output_paths(
        project_directory=output_root,
        dataset_path=selected_data_path,
        grammar_name=grammar_type,
        maximum_elements=nr_elements,
        filename_prefix=output_filename_prefix,
        filename_suffix=args.filename_suffix,
        channel=selected_channel,
    )

    plot_path_converged, summary_path_converged = build_fit_output_paths(
        project_directory=output_root,
        dataset_path=selected_data_path,
        grammar_name=grammar_type,
        maximum_elements=nr_elements,
        filename_prefix=output_filename_prefix,
        filename_suffix=args.final_filename_suffix,
        channel=selected_channel,
    )


    if args.show_plots:
        plot_circuit_fits(
            measured_impedance=measured_impedance,
            results=results,
            output_path=plot_path,
            reference_impedance=reference_impedance,
            reference_label=reference_circuit,
            save_output=False, show=True,
            plot_title=args.plot_title,
        )

    dataset_label = selected_data_path.stem
    if selected_channel is not None:
        dataset_label += f"/{selected_channel}"
    final_plot_title = (
        f"{args.final_plot_title}\n"
        f"{dataset_label} | {grammar_type}, up to {nr_elements} elements | "
        f"{args.loss}, {RESIDUAL_SCALE} scaling, f_scale={args.f_scale:g} | "
        f"{args.number_starts} starts | ranked by {sort_second_round}"
    )

    plot_circuit_fits(
        measured_impedance=measured_impedance,
        results=besties,
        output_path=plot_path_converged,
        reference_impedance=reference_impedance,
        reference_label=reference_circuit,
        save_output = SAVE_RESULTS, show=args.show_plots,
        plot_title=final_plot_title
    )

    residual_paths = {}
    for stage_name, stage_results, stage_path, stage_settings, stage_title in (
        ("first_round", results, plot_path, initial_settings, "First-round residuals"),
        ("refined", besties, plot_path_converged, final_settings, "Reoptimized residuals"),
    ):
        residual_path = output_root / "Results" / "Plots" / "Residuals" / (
            stage_path.stem + "_residuals.png"
        )
        residual_paths[stage_name] = residual_path
        plot_fit_residuals(
            frequency, measured_impedance, stage_results, residual_path,
            reference_impedance=reference_impedance,
            reference_label=reference_circuit,
            real_scale=real_residual_scale, imag_scale=imag_residual_scale,
            f_scale=stage_settings["f_scale"], scale_type=RESIDUAL_SCALE,
            plot_title=stage_title, save_output=SAVE_RESULTS, show=args.show_residual_plots,
            loss=stage_settings["loss"],
        )
        if SAVE_RESULTS:
            print(f"Saved residual plot: {residual_path}")

    if SAVE_RESULTS:
        run_settings = {
            "residual_scale": RESIDUAL_SCALE,
            "loss": args.loss,
            "scatter_floor": args.scatter_floor,
            "spectrum_column_index": args.spectrum_column_index,
            "number_starts": args.number_starts,
            "random_seed": args.random_seed,
            "initial_max_nfev_per_parameter": INITIAL_MAX_NFEV_PER_PARAMETER,
            "first_round_ranking_metric": sort_first_round,
            "second_round_ranking_metric": sort_second_round,
            "combinatorial_element_weight": args.combinatorial_element_weight,
            "combinatorial_arrangement_weight": args.combinatorial_arrangement_weight,
            "reoptimization_error_margin": args.reoptimization_error_margin,
            "refine_all": args.refine_all,
        }
        export_fit_summary(
            results=results,
            output_path=summary_path,
            plot_path=None,
            dataset_path=selected_data_path,
            circuit_path=CIRCUIT_PATH,
            grammar_name=collection_name,
            maximum_elements=nr_elements,
            optimizer="least_squares",
            optimizer_settings=initial_settings,
            frequency=frequency,
            ranking_metric=sort_first_round,
            run_settings=run_settings,
            dataset_info=dataset_info,
            fit_stage="first_round",
            residual_plot_path=residual_paths["first_round"],
        )
        export_fit_summary(
            results=besties,
            output_path=summary_path_converged,
            plot_path=plot_path_converged,
            dataset_path=selected_data_path,
            circuit_path=CIRCUIT_PATH,
            grammar_name=collection_name,
            maximum_elements=nr_elements,
            optimizer="least_squares",
            optimizer_settings=final_settings,
            frequency=frequency,
            ranking_metric=sort_second_round,
            run_settings=run_settings,
            dataset_info=dataset_info,
            fit_stage="refined",
            residual_plot_path=residual_paths["refined"],
        )

        print(f"Saved fit summary first round: {summary_path}")
        print(f"Saved plot second round: {plot_path_converged}")
        print(f"Saved fit summary second round: {summary_path_converged}")
    else:
        print("Fitting done, results not saved")


if __name__ == "__main__":
    main()
