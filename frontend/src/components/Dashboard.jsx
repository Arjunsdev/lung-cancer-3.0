import React, { useState } from 'react';
import { analyzeScan, getReportUrl } from '../api';
import { UploadCloud, AlertTriangle, Layers, Download, Copy, CheckCheck } from 'lucide-react';

const Dashboard = ({ patient, onReset }) => {
    const [file, setFile] = useState(null);
    const [loading, setLoading] = useState(false);
    const [result, setResult] = useState(null);
    const [error, setError] = useState(null);
    const [patientUid, setPatientUid] = useState(patient.patient_uid || null);
    const [copied, setCopied] = useState(false);

    const handleFileChange = (e) => {
        const selectedFile = e.target.files[0];
        if (selectedFile) setFile(selectedFile);
    };

    const handleAnalyze = async () => {
        if (!file) return;
        setLoading(true);
        setError(null);

        // Load stored uid — covers the case where this session already did a scan
        const storedUid = sessionStorage.getItem(`patient_uid_${patient.name}`);
        const effectiveUid = patientUid || storedUid || null;

        const formData = new FormData();
        formData.append('name', patient.name);
        formData.append('age', patient.age);
        formData.append('file', file);
        if (effectiveUid) {
            formData.append('patient_uid', effectiveUid);
        }

        try {
            const response = await analyzeScan(formData);
            const data = response.data;
            setResult(data);
            // Persist patient_uid so repeat scans in this session link to same patient
            if (data.patient_uid) {
                setPatientUid(data.patient_uid);
                sessionStorage.setItem(`patient_uid_${patient.name}`, data.patient_uid);
            }
        } catch (err) {
            console.error(err);
            const detail = err?.response?.data?.detail;
            setError(detail || "Analysis failed. Please ensure the backend is running.");
        } finally {
            setLoading(false);
        }
    };


    const copyUid = () => {
        if (!patientUid) return;
        navigator.clipboard.writeText(patientUid);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
    };

    const growthPct = result?.analysis?.growth_percentage ?? 0;
    const hasGrowthData = result?.analysis?.growth_percentage !== undefined && result.analysis.growth_percentage !== 0;

    return (
        <div className="max-w-7xl mx-auto p-6 space-y-6">

            {/* Top Info Bar */}
            <div className="bg-panel p-4 rounded-lg border border-gray-800 flex flex-wrap justify-between items-center gap-3">
                <div>
                    <h2 className="text-xl font-bold text-white">{patient.name}</h2>
                    <p className="text-secondary text-sm">Age: {patient.age} | Study Date: {new Date().toLocaleDateString()}</p>
                </div>

                {/* Patient ID Badge */}
                {patientUid && (
                    <div className="flex items-center gap-2 bg-gray-900 border border-gray-700 rounded-lg px-4 py-2">
                        <div>
                            <div className="text-xs text-secondary uppercase tracking-widest mb-0.5">Patient ID</div>
                            <div className="font-mono font-bold text-accent tracking-widest">{patientUid}</div>
                        </div>
                        <button
                            onClick={copyUid}
                            title="Copy Patient ID"
                            className="ml-2 text-secondary hover:text-white transition-colors"
                        >
                            {copied ? <CheckCheck className="w-4 h-4 text-green-400" /> : <Copy className="w-4 h-4" />}
                        </button>
                    </div>
                )}

                <button onClick={onReset} className="text-sm text-secondary hover:text-white underline">
                    New Patient
                </button>
            </div>

            {/* New Patient UID callout — show only after first successful analysis for a new patient */}
            {result?.is_new_patient && patientUid && (
                <div className="bg-cyan-900/20 border border-cyan-700 rounded-lg p-4 text-sm">
                    <p className="text-cyan-300 font-bold mb-1">🆕 New Patient Registered!</p>
                    <p className="text-secondary">
                        Save this Patient ID: <span className="font-mono font-bold text-accent">{patientUid}</span>
                    </p>
                    <p className="text-secondary text-xs mt-1">
                        Use it next time to link scans, enable growth tracking, and view history.
                    </p>
                    <button
                        onClick={copyUid}
                        className="mt-2 text-xs bg-cyan-800 hover:bg-cyan-700 text-white px-3 py-1 rounded transition-colors"
                    >
                        {copied ? '✓ Copied!' : 'Copy Patient ID'}
                    </button>
                </div>
            )}

            {/* Main Content Grid */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

                {/* Left Col: Upload */}
                <div className="space-y-6">
                    <div className="bg-panel p-6 rounded-xl border border-gray-800">
                        <h3 className="text-lg font-bold mb-4 flex items-center text-accent">
                            <UploadCloud className="w-5 h-5 mr-2" /> Upload Scan
                        </h3>

                        <div className="border-2 border-dashed border-gray-700 rounded-lg p-8 text-center hover:border-accent transition-colors">
                            <input
                                type="file"
                                id="scanUpload"
                                className="hidden"
                                onChange={handleFileChange}
                                accept=".dcm,.png,.jpg,.jpeg"
                            />
                            <label htmlFor="scanUpload" className="cursor-pointer block">
                                <div className="flex flex-col items-center">
                                    <Layers className="w-10 h-10 text-secondary mb-3" />
                                    <span className="text-text font-medium bg-gray-800 px-4 py-2 rounded-md hover:bg-gray-700 transition">
                                        Select DICOM / Image
                                    </span>
                                </div>
                            </label>
                            {file && (
                                <div className="mt-4 text-sm text-green-400">
                                    ✓ {file.name}
                                </div>
                            )}
                        </div>

                        <button
                            onClick={handleAnalyze}
                            disabled={!file || loading}
                            className={`w-full mt-6 py-3 rounded-lg font-bold transition-all ${!file || loading
                                ? 'bg-gray-700 text-gray-400 cursor-not-allowed'
                                : 'bg-accent hover:bg-cyan-500 text-black shadow-lg hover:shadow-cyan-500/20'
                                }`}
                        >
                            {loading ? 'Processing via AI Pipeline...' : 'Run Analysis'}
                        </button>

                        {error && <div className="mt-4 p-3 bg-red-900/30 text-red-200 text-sm rounded border border-red-800">{error}</div>}
                    </div>

                    {/* Protocols */}
                    <div className="bg-panel p-5 rounded-xl border border-gray-800 text-sm text-secondary">
                        <h4 className="font-bold text-white mb-2 flex items-center"><AlertTriangle className="w-4 h-4 mr-2" /> Protocols</h4>
                        <ul className="list-disc list-inside space-y-1">
                            <li>DICOM: lung windowing applied automatically.</li>
                            <li>JPG/PNG: CLAHE contrast enhancement applied.</li>
                            <li>Verify patient ID before finalizing.</li>
                            <li>Growth tracking requires ≥2 scans with the same Patient ID.</li>
                        </ul>
                    </div>
                </div>

                {/* Center / Right Col: Results */}
                <div className="lg:col-span-2">
                    {result ? (
                        <div className="space-y-6">

                            {/* Metrics Cards */}
                            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                                <div className="bg-panel p-4 rounded-lg border border-gray-700 col-span-2">
                                    <div className="text-secondary text-xs uppercase font-bold">Histological Type</div>
                                    <div className={`text-xl font-bold mt-1 ${result.analysis.nodules_detected && result.analysis.classification !== 'Benign' ? 'text-red-400' : 'text-green-400'}`}>
                                        {result.analysis.nodules_detected ? result.analysis.classification : "No Nodule"}
                                    </div>
                                    {result.analysis.nodules_detected && (
                                        <div className="text-xs text-secondary mt-1">Histopathological confirmation recommended</div>
                                    )}
                                </div>

                                <div className="bg-panel p-4 rounded-lg border border-gray-700">
                                    <div className="text-secondary text-xs uppercase font-bold">Subtype Confidence</div>
                                    <div className="text-xl font-bold mt-1 text-white">
                                        {result.analysis.malignancy_prob
                                            ? (result.analysis.malignancy_prob * 100).toFixed(1) + '%'
                                            : "N/A"}
                                    </div>
                                </div>

                                <div className="bg-panel p-4 rounded-lg border border-gray-700">
                                    <div className="text-secondary text-xs uppercase font-bold">Detection Confidence</div>
                                    <div className="text-xl font-bold mt-1 text-white">
                                        {result.analysis.confidence
                                            ? (result.analysis.confidence * 100).toFixed(1) + '%'
                                            : "N/A"}
                                    </div>
                                </div>



                            </div>

                            {/* Images */}
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                                <div className="bg-panel p-2 rounded-lg border border-gray-800">
                                    <div className="text-xs text-secondary mb-2 text-center uppercase tracking-wider">Detection Overlay</div>
                                    <img
                                        src={`http://localhost:8000/${result.analysis.image_path}`}
                                        alt="Detection"
                                        className="w-full h-64 object-contain bg-black rounded"
                                    />
                                </div>
                                <div className="bg-panel p-2 rounded-lg border border-gray-800">
                                    <div className="text-xs text-secondary mb-2 text-center uppercase tracking-wider">Grad-CAM Heatmap</div>
                                    <img
                                        src={`http://localhost:8000/${result.analysis.gradcam_path}`}
                                        alt="Grad-CAM"
                                        className="w-full h-64 object-contain bg-black rounded"
                                    />
                                </div>
                            </div>

                            {/* Report */}
                            <div className="flex justify-end pt-2">
                                <a
                                    href={getReportUrl(result.study_id)}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="flex items-center space-x-2 bg-indigo-600 hover:bg-indigo-500 text-white px-6 py-3 rounded-lg font-bold transition-colors"
                                >
                                    <Download className="w-5 h-5" />
                                    <span>Download Full Radiology Report</span>
                                </a>
                            </div>
                        </div>
                    ) : (
                        <div className="h-full bg-panel rounded-xl border border-gray-800 border-dashed flex items-center justify-center text-secondary min-h-[400px]">
                            <div className="text-center">
                                <ActivityMonitor />
                                <p className="mt-4">Upload a scan and click Run Analysis</p>
                            </div>
                        </div>
                    )}
                </div>
            </div>
        </div>
    );
};

const ActivityMonitor = () => (
    <div className="flex space-x-1 items-end h-8 justify-center">
        <div className="w-2 h-4 bg-gray-700 animate-pulse"></div>
        <div className="w-2 h-8 bg-gray-600 animate-pulse delay-75"></div>
        <div className="w-2 h-6 bg-gray-700 animate-pulse delay-150"></div>
    </div>
);

export default Dashboard;
