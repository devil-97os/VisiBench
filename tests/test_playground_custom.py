import pytest
from api.workspace import image_and_truth
from api.studio import Evaluation
from visibench.evaluation.scoring import score

@pytest.mark.parametrize("question, expected",[
 ("what is the value of home in thursday?\n",4035),
 ("What is the value of Catalog on Thursday?",1765),
 ("What is the value of Home on Wednesday?",2790),
 ("What is the total?",None),
 ("What is the value of Home on Thursday or Friday?",None)])
def test_custom_question_override(question,expected):
    request=dict(source="6870a9a91fa2d7ebb14fb58eae77e22e",sample="interactive_v2_42_table_000001_q01",question=question)
    _,sent,truth=image_and_truth(request)
    assert sent==question
    assert (truth["answer"] if truth else None)==expected
    if expected==4035:assert not score(truth,"1765.")["correct"]

@pytest.mark.parametrize("provider",["gemini","groq"])
def test_confirmation_gate(provider):
    settings=dict(models=[provider],source="diagnostic",sample="example")
    with pytest.raises(ValueError):Evaluation(**settings)
    assert Evaluation(**settings,free_only=True).free_only
