import React, { useState } from 'react';
import { User, Calendar, Hash, UserPlus, Users } from 'lucide-react';

const PatientEntry = ({ onNext }) => {
    const [mode, setMode] = useState('new'); // 'new' | 'returning'
    const [name, setName] = useState('');
    const [age, setAge] = useState('');
    const [patientUid, setPatientUid] = useState('');
    const [uidError, setUidError] = useState('');

    const handleSubmit = (e) => {
        e.preventDefault();
        setUidError('');

        if (mode === 'returning') {
            if (!patientUid.trim()) {
                setUidError('Please enter a valid Patient ID.');
                return;
            }
            // Pass uid so Dashboard can send it to the backend
            onNext({ name, age, patient_uid: patientUid.trim().toUpperCase() });
        } else {
            // New patient — no uid yet, backend will generate one
            onNext({ name, age, patient_uid: null });
        }
    };

    return (
        <div className="flex items-center justify-center h-[80vh]">
            <div className="bg-panel p-8 rounded-xl shadow-2xl border border-gray-800 w-full max-w-md">
                <h2 className="text-2xl font-bold mb-2 text-center text-accent">Study Entry</h2>
                <p className="text-secondary text-sm text-center mb-6">
                    Register a new patient or continue with an existing Patient ID
                </p>

                {/* Mode Toggle */}
                <div className="flex rounded-lg overflow-hidden border border-gray-700 mb-6">
                    <button
                        type="button"
                        onClick={() => setMode('new')}
                        className={`flex-1 flex items-center justify-center gap-2 py-2.5 text-sm font-semibold transition-colors ${mode === 'new'
                                ? 'bg-accent text-black'
                                : 'bg-gray-800 text-secondary hover:text-white'
                            }`}
                    >
                        <UserPlus className="w-4 h-4" /> New Patient
                    </button>
                    <button
                        type="button"
                        onClick={() => setMode('returning')}
                        className={`flex-1 flex items-center justify-center gap-2 py-2.5 text-sm font-semibold transition-colors ${mode === 'returning'
                                ? 'bg-accent text-black'
                                : 'bg-gray-800 text-secondary hover:text-white'
                            }`}
                    >
                        <Users className="w-4 h-4" /> Returning Patient
                    </button>
                </div>

                <form onSubmit={handleSubmit} className="space-y-5">

                    {/* Patient ID — only for returning patients */}
                    {mode === 'returning' && (
                        <div>
                            <label className="block text-sm text-secondary mb-2">
                                Patient ID
                                <span className="ml-1 text-red-400">*</span>
                            </label>
                            <div className="relative">
                                <Hash className="absolute left-3 top-3 text-secondary w-5 h-5" />
                                <input
                                    type="text"
                                    value={patientUid}
                                    onChange={(e) => setPatientUid(e.target.value)}
                                    className="w-full bg-background border border-gray-700 rounded-lg py-3 pl-10 pr-4 text-text focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent transition-colors font-mono uppercase tracking-widest"
                                    placeholder="e.g. PT-A1B2C3D4"
                                    required
                                />
                            </div>
                            {uidError && (
                                <p className="text-red-400 text-xs mt-1">{uidError}</p>
                            )}
                        </div>
                    )}

                    {/* Patient Name */}
                    <div>
                        <label className="block text-sm text-secondary mb-2">Patient Name</label>
                        <div className="relative">
                            <User className="absolute left-3 top-3 text-secondary w-5 h-5" />
                            <input
                                type="text"
                                value={name}
                                onChange={(e) => setName(e.target.value)}
                                className="w-full bg-background border border-gray-700 rounded-lg py-3 pl-10 pr-4 text-text focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent transition-colors"
                                placeholder="e.g. John Doe"
                                required
                            />
                        </div>
                    </div>

                    {/* Age */}
                    <div>
                        <label className="block text-sm text-secondary mb-2">Age</label>
                        <div className="relative">
                            <Calendar className="absolute left-3 top-3 text-secondary w-5 h-5" />
                            <input
                                type="number"
                                value={age}
                                onChange={(e) => setAge(e.target.value)}
                                className="w-full bg-background border border-gray-700 rounded-lg py-3 pl-10 pr-4 text-text focus:outline-none focus:border-accent focus:ring-1 focus:ring-accent transition-colors"
                                placeholder="Years"
                                min="0"
                                max="120"
                                required
                            />
                        </div>
                    </div>

                    <div className="pt-2">
                        {mode === 'new' && (
                            <div className="text-xs text-secondary mb-4 bg-gray-900/50 p-3 rounded border border-gray-800">
                                <strong className="text-white">New Patient:</strong> A unique Patient ID will be generated.
                                Save it after registration to track future scans and measure tumour growth.
                            </div>
                        )}
                        {mode === 'returning' && (
                            <div className="text-xs text-secondary mb-4 bg-gray-900/50 p-3 rounded border border-gray-800">
                                <strong className="text-white">Returning Patient:</strong> Enter your Patient ID to link
                                this scan with your previous studies. Growth calculations require prior scans.
                            </div>
                        )}
                        <button
                            type="submit"
                            className="w-full bg-accent hover:bg-cyan-500 text-black font-bold py-3 rounded-lg transition-transform active:scale-95"
                        >
                            {mode === 'new' ? 'Register & Start Analysis' : 'Continue Workflow'}
                        </button>
                    </div>
                </form>
            </div>
        </div>
    );
};

export default PatientEntry;
