# main.py

import turbopuffer
import voyageai
import requests
import pandas as pd
from datetime import datetime
import json

# --- 1. CONFIGURATION AND KEYS ---
# NOTE: For a real application, these should be stored securely as environment variables.
TURBOPUFFER_API_KEY = "tpuf_wTbagsVtzNmVfzDm48lNeszzJdTaCOUF"
VOYAGE_API_KEY = "pa-vNEmoJfc5evP_SSvpxIAj3uFzs9dfppEZkpx-3kOFZy"

# The email i used to communicate with Mercor.
YOUR_EMAIL = "deepeshsah1411@gmail.com" 

# --- 2. INITIALIZE API CLIENTS ---
try:
    tpuf = turbopuffer.Turbopuffer(api_key=TURBOPUFFER_API_KEY)
    ns = tpuf.namespace("search-test-v4")
    voyage_client = voyageai.Client(api_key=VOYAGE_API_KEY)
    print("API clients initialized successfully.")
except Exception as e:
    print(f"Error initializing API clients: {e}")
    exit()

# --- 3. DATA LOADING ---
def load_queries(file_path='queries.csv'):
    """
    Loads the test queries from the provided CSV file into a list of dictionaries.
    It parses the criteria strings into lists for easier processing.
    """
    try:
        df = pd.read_csv(file_path)
        # Convert comma-separated strings in criteria columns into lists
        df['hard_criteria'] = df['hard_criteria'].apply(lambda x: [i.strip() for i in x.split(',')])
        df['soft_criteria'] = df['soft_criteria'].apply(lambda x: [i.strip() for i in x.split(',')])
        print("Test queries loaded successfully.")
        return df.to_dict('records')
    except FileNotFoundError:
        print(f"Error: The file '{file_path}' was not found. Please ensure it's in the same directory.")
        return []

# --- 4. INITIAL RETRIEVAL STAGE ---
def initial_retrieval(natural_language_query: str, top_k: int = 200):
    """
    Takes a natural language query, embeds it using Voyage AI, and fetches an initial
    set of candidates from Turbopuffer using vector search. A larger `top_k` provides
    a better pool for the re-ranking stage.
    """
    print(f"Embedding query: '{natural_language_query}'")
    try:
        response = voyage_client.embed([natural_language_query], model="voyage-3", input_type="query")
        query_vector = response.embeddings[0]

        print(f"Querying Turbopuffer for top {top_k} candidates...")
        result = ns.query(
            rank_by=("vector", "ANN", query_vector),
            top_k=top_k,
            include_attributes=True,
        )
        
        candidates = [row.attributes for row in result.rows]
        print(f"Retrieved {len(candidates)} initial candidates.")
        return candidates
    except Exception as e:
        print(f"An error occurred during initial retrieval: {e}")
        return []

# --- 5. RE-RANKING LOGIC AND HELPER FUNCTIONS ---

def check_min_experience(candidate: dict, min_years: int) -> bool:
    """
    Checks if a candidate meets a minimum number of years of experience.
    It calculates duration from start and end years, handling current roles.
    """
    total_experience = 0
    current_year = datetime.now().year
    
    start_years = candidate.get('exp_start_years', [])
    end_years = candidate.get('exp_end_years', [])

    if not start_years:
        return False

    for i in range(len(start_years)):
        try:
            start = int(start_years[i])
            # If end_years[i] is empty or not a valid string, it's a current job
            end_str = end_years[i] if i < len(end_years) else ""
            end = current_year if not end_str or not end_str.strip().isdigit() else int(end_str)
            total_experience += (end - start)
        except (ValueError, TypeError):
            continue # Skip if year is not a valid number
            
    return total_experience >= min_years

def has_degree(candidate: dict, degree_type: str) -> bool:
    """Checks if a candidate has a specific degree in their education history."""
    degrees = candidate.get('deg_degrees', [])
    if not degrees:
        return False
    return any(degree_type.lower() in d.lower() for d in degrees)

def keyword_score(candidate: dict, keywords: list) -> int:
    """
    Scores a candidate based on the presence of keywords in their profile summary,
    job titles, and fields of study.
    """
    score = 0
    text_blob = " ".join([
        str(candidate.get('rerankSummary', '')),
        " ".join(candidate.get('exp_titles', [])),
        " ".join(candidate.get('deg_fos', [])),
    ]).lower()
    
    for keyword in keywords:
        if keyword.lower() in text_blob:
            score += 1
    return score

def rerank_candidates(candidates: list, hard_criteria: list, soft_criteria: list) -> list:
    """
    Filters candidates by hard criteria and then scores and sorts them by soft criteria.
    This is the core business logic of the search system.
    """
    # Stage 1: Hard Criteria Filtering
    filtered_candidates = []
    for candidate in candidates:
        passes_all_hard_criteria = True
        for criterion in hard_criteria:
            if not criterion: continue # Skip empty criteria
            
            passes = False
            # Map string criteria to helper functions
            if criterion == 'three_plus_years_experience':
                passes = check_min_experience(candidate, 3)
            elif criterion == 'has_jd_degree':
                passes = has_degree(candidate, 'jd') or has_degree(candidate, 'juris doctor')
            elif criterion == 'two_plus_years_banking':
                 passes = check_min_experience(candidate, 2)
            elif criterion == 'mba_us_university':
                 # Assumption: Since university location isn't provided, checking for 'MBA' is the best proxy.
                 passes = has_degree(candidate, 'mba')

            if not passes:
                passes_all_hard_criteria = False
                break
        
        if passes_all_hard_criteria:
            filtered_candidates.append(candidate)

    print(f"Retained {len(filtered_candidates)} candidates after hard criteria filtering.")

    # Stage 2: Soft Criteria Scoring
    scored_candidates = []
    for candidate in filtered_candidates:
        soft_score = 0
        for criterion in soft_criteria:
            if not criterion: continue # Skip empty criteria
            
            # Map string criteria to keyword lists for scoring
            if criterion == 'corporate_transaction_experience':
                soft_score += keyword_score(candidate, ['corporate transaction', 'm&a', 'merger', 'acquisition', 'due diligence'])
            elif criterion == 'irs_audit_experience':
                soft_score += keyword_score(candidate, ['irs', 'audit', 'tax controversy', 'tax dispute'])
            elif criterion == 'legal_writing_expertise':
                 soft_score += keyword_score(candidate, ['legal writing', 'drafting', 'legal research', 'briefs', 'motions'])
            elif criterion == 'healthcare_investment_banking_experience':
                 soft_score += keyword_score(candidate, ['healthcare', 'investment banking', 'private equity', 'biotech', 'pharma'])
            elif criterion == 'healthcare_ma_transactions':
                 soft_score += keyword_score(candidate, ['m&a', 'healthcare', 'merger', 'acquisition'])
            elif criterion == 'healthcare_metrics_knowledge':
                 soft_score += keyword_score(candidate, ['financial modeling', 'valuation', 'dcf', 'lbo', 'healthcare metrics'])
        
        candidate['soft_score'] = soft_score
        scored_candidates.append(candidate)

    # Stage 3: Sort by soft score in descending order
    sorted_candidates = sorted(scored_candidates, key=lambda x: x.get('soft_score', 0), reverse=True)
    
    return sorted_candidates

# --- 6. EVALUATION SUBMISSION ---
def evaluate_submission(config_path: str, object_ids: list):
    """
    Submits the final ranked list of candidate IDs to the Mercor evaluation endpoint
    and prints the response.
    """
    url = "https://mercor-dev--search-eng-interview.modal.run/evaluate"
    headers = {
        "Content-Type": "application/json",
        "Authorization": YOUR_EMAIL
    }
    # Ensure submission contains exactly 10 IDs as required for private scoring.
    if len(object_ids) != 10:
        print(f"Warning: Number of candidates is {len(object_ids)}. Submission requires 10.")
        return

    payload = {
        "config_path": config_path,
        "object_ids": object_ids
    }

    print(f"\nSubmitting evaluation for '{config_path}' with 10 candidates...")
    
    try:
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status() # Raise an exception for bad status codes (4xx or 5xx)
        
        print("Evaluation submitted successfully!")
        print("--- EVALUATION RESPONSE ---")
        print(json.dumps(response.json(), indent=2))
        print("---------------------------\n")
        return response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error submitting evaluation: {e}")
        if 'response' in locals():
            print(f"Response Body: {response.text}")
        return None

# --- 7. MAIN EXECUTION ORCHESTRATOR ---
def main():
    """
    Main function to run the entire pipeline: load queries, process each one,
    and submit for evaluation.
    """
    if YOUR_EMAIL == "aksh@mercor.com":
        print("!!! WARNING: Please replace the placeholder YOUR_EMAIL in the script with your own email address. !!!\n")
        return

    queries = load_queries()
    if not queries:
        return

    for query in queries:
        config_path = query['config_path']
        natural_language = query['natural_language_query']
        hard = query['hard_criteria']
        soft = query['soft_criteria']
        
        print(f"\n{'='*25} PROCESSING QUERY: {config_path} {'='*25}")
        
        # Step 1: Get an initial, broad set of candidates
        initial_candidates = initial_retrieval(natural_language)
        if not initial_candidates:
            print("Skipping query due to retrieval failure.")
            continue
        
        # Step 2: Filter and sort these candidates based on criteria
        ranked_candidates = rerank_candidates(initial_candidates, hard, soft)
        
        # Step 3: Prepare the final list of 10 IDs for submission
        final_ids = [c['_id'] for c in ranked_candidates]

        # Step 4: Ensure the list has exactly 10 candidates for submission.
        # If re-ranking yields fewer than 10, pad the list with candidates
        # from the initial retrieval who were filtered out.
        if len(final_ids) < 10:
            print(f"Found only {len(final_ids)} candidates after ranking. Padding with initial results.")
            initial_ids_set = {c['_id'] for c in initial_candidates}
            ranked_ids_set = set(final_ids)
            
            # Find IDs from the initial set that were not in the ranked set
            padding_ids = [id for id in initial_ids_set if id not in ranked_ids_set]
            
            # Add the required number of padding IDs
            needed = 10 - len(final_ids)
            final_ids.extend(padding_ids[:needed])

        # Truncate to exactly 10
        final_ids = final_ids[:10]
        
        # Step 5: Submit the final list for evaluation
        if len(final_ids) == 10:
            evaluate_submission(config_path, final_ids)
        else:
            print(f"Could not gather 10 candidates for '{config_path}'. Final count: {len(final_ids)}. Skipping submission.")

if __name__ == "__main__":
    main()