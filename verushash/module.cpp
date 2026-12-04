// Python binding for the portable VerusHash module, compatible with the functions of
// VerusCoin/verushashpy that ElectrumX calls. Every function takes bytes and returns 32 bytes.
#define PY_SSIZE_T_CLEAN
#include <Python.h>

#include "verushash_core.h"

typedef void (*hash_fn)(unsigned char *out, const unsigned char *in, size_t len);

static PyObject *run(PyObject *args, hash_fn fn)
{
    Py_buffer data;
    if (!PyArg_ParseTuple(args, "y*", &data))
        return NULL;
    unsigned char out[32];
    Py_BEGIN_ALLOW_THREADS
    fn(out, (const unsigned char *)data.buf, (size_t)data.len);
    Py_END_ALLOW_THREADS
    PyBuffer_Release(&data);
    return PyBytes_FromStringAndSize((const char *)out, sizeof(out));
}

// every thread hashes with hashers of its own (see verushash_core.cpp), so no lock is needed
#define WRAP(name, fn) \
    static PyObject *name(PyObject *self, PyObject *args) { return run(args, fn); }

WRAP(py_v1, verushash_v1)
WRAP(py_v2, verushash_v2)
WRAP(py_v2b, verushash_v2b)
WRAP(py_v2b1, verushash_v2b1)
WRAP(py_block, verushash_block)
WRAP(py_v2b3, verushash_v2b3)

static PyMethodDef methods[] = {
    {"verushash", py_v1, METH_VARARGS, "VerusHash 1.0"},
    {"verushash_v2", py_v2, METH_VARARGS, "VerusHash 2.0"},
    {"verushash_v2b", py_v2b, METH_VARARGS, "VerusHash 2.0b"},
    {"verushash_v2b1", py_v2b1, METH_VARARGS, "VerusHash 2.1"},
    // like verushashpy, verushash_v2b2 is the daemon's block hash (CBlockHeader::GetVerusV2Hash):
    // VerusHash 2.2, or 2.3 from solution version 9, after clearing matched merge mining data
    {"verushash_v2b2", py_block, METH_VARARGS, "Block hash of a serialized VERUS_V2 header, as the Verus daemon computes it"},
    {"verushash_v2b3", py_v2b3, METH_VARARGS, "VerusHash 2.3"},
    {NULL, NULL, 0, NULL}};

static struct PyModuleDef module = {PyModuleDef_HEAD_INIT, "verushash", NULL, -1, methods};

PyMODINIT_FUNC PyInit_verushash(void)
{
    return PyModule_Create(&module);
}
