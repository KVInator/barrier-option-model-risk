execute_process(COMMAND "${program}" ${arguments}
    RESULT_VARIABLE status ERROR_VARIABLE diagnostic)
string(STRIP "${diagnostic}" diagnostic)
if(NOT status STREQUAL "1" OR NOT diagnostic STREQUAL expected)
    message(FATAL_ERROR "Expected exit 1 with '${expected}', got ${status} with '${diagnostic}'")
endif()
