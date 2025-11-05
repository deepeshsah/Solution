# Mercor Software Engineering Interview Submission

This repository contains my solution for the Mercor Software Engineering take-home challenge. The goal is to build a search and re-ranking pipeline to find qualified candidates from a database of user profiles based on a set of criteria.

## My Approach

The solution implements a two-stage search pipeline designed to prioritize accuracy and relevance according to the specified "hard" and "soft" criteria.

1.  **Stage 1: Initial Retrieval (Broad Search)**
    *   The `natural_language_query` for each test case is first embedded into a high-dimensional vector using the **Voyage AI `voyage-3` model**.
    *   This query vector is then used to perform an Approximate Nearest Neighbor (ANN) search against the **Turbopuffer** vector database.
    *   A relatively large number of candidates (200) are retrieved in this stage to create a rich pool of potentially relevant profiles for the next stage. This ensures we don't prematurely discard good candidates who might be a slightly weaker semantic match but a perfect fit on the hard criteria.

2.  **Stage 2: Re-ranking (Filtering and Scoring)**
    This stage processes the candidates from the retrieval stage with fine-grained business logic.
    *   **Hard Criteria Filtering:** Each candidate is rigorously checked against all specified "hard criteria" (e.g., `has_jd_degree`, `three_plus_years_experience`). If a candidate fails even one hard criterion, they are immediately discarded. This ensures 100% compliance with non-negotiable requirements.
    *   **Soft Criteria Scoring:** Candidates who pass the hard filter are then scored based on the "soft criteria." This is done using a keyword-matching system that searches for relevant terms within the candidate's `rerankSummary`, job titles (`exp_titles`), and fields of study (`deg_fos`). Each match increments the candidate's `soft_score`.
    *   **Final Sorting:** The candidates are sorted in descending order based on their `soft_score`. The candidate with the highest score is considered the best match.

Finally, the top 10 ranked candidate IDs are submitted to the evaluation endpoint. If the re-ranking process yields fewer than 10 candidates, the list is padded with the next best candidates from the initial retrieval stage to meet the submission requirement of 10 candidates.

## Assumptions Made

*   **MBA from a U.S. University:** The provided schema does not contain location data for universities. Therefore, the `mba_us_university` hard criterion was simplified to check only for the presence of an "MBA" degree.
*   **Banking Experience:** The `two_plus_years_banking` criterion is interpreted as checking for at least two years of *total* professional experience, as reliably identifying "investment banking" roles from titles alone would require a more complex job title classification model. This approach serves as a reasonable proxy for the given time limit.
*   **Experience Calculation:** Experience is calculated based on the start and end years (`exp_start_years`, `exp_end_years`). Roles with an empty end year are assumed to be current, and the duration is calculated up to the current year.

## How to Run the Project

1.  **Clone the Repository**
    ```bash
    git clone <repository-url>
    cd <repository-folder>
    ```

2.  **Set Up a Virtual Environment**
    ```bash
    python -m venv venv
    source venv/bin/activate  # On Windows, use `venv\Scripts\activate`
    ```

3.  **Install Dependencies**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Update Your Email Address**
    Open the `main.py` file and **replace the placeholder email** with the one you used to communicate with Mercor. This is crucial for the evaluation endpoint to authorize your requests.

    ```python
    # in main.py, line 12
    YOUR_EMAIL = "email" # <--- REPLACE THIS
    ```

5.  **Run the Script**
    ```bash
    python main.py
    ```
    The script will process each query from `queries.csv` and print the evaluation results to the console.

## Project Structure

*   `main.py`: The main Python script containing all the logic for the pipeline.
*   `queries.csv`: The CSV file containing the public set of test queries.
*   `requirements.txt`: A list of required Python libraries for `pip`.
*   `README.md`: This documentation file.