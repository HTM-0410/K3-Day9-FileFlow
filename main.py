import os
import json
import glob
from src.data_engine import DataEngine
from src.agents import CoordinatorAgent

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(base_dir, "data")
    input_dir = os.path.join(base_dir, "input")
    output_dir = os.path.join(base_dir, "output")
    logging_dir = os.path.join(base_dir, "logging")

    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(logging_dir, exist_ok=True)

    print("Initializing Data Engine...")
    data_engine = DataEngine(data_dir)
    coordinator = CoordinatorAgent(data_engine)

    input_files = sorted(glob.glob(os.path.join(input_dir, "EC_*.json")))
    print(f"Found {len(input_files)} input cases.")

    all_traces = []

    for file_path in input_files:
        with open(file_path, "r", encoding="utf-8") as f:
            case_input = json.load(f)

        case_id = case_input["case_id"]
        output_data, traces = coordinator.process_case(case_input)
        all_traces.extend(traces)

        # Write to output folder
        output_file_path = os.path.join(output_dir, f"{case_id}.json")
        with open(output_file_path, "w", encoding="utf-8") as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)

    # Write trace.jsonl to root and logging directory
    root_trace_path = os.path.join(base_dir, "trace.jsonl")
    logging_trace_path = os.path.join(logging_dir, "trace.jsonl")

    with open(root_trace_path, "w", encoding="utf-8") as f:
        for trace in all_traces:
            f.write(json.dumps(trace, ensure_ascii=False) + "\n")

    with open(logging_trace_path, "w", encoding="utf-8") as f:
        for trace in all_traces:
            f.write(json.dumps(trace, ensure_ascii=False) + "\n")

    print(f"Successfully processed {len(input_files)} cases.")

if __name__ == "__main__":
    main()
